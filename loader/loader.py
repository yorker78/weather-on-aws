import json
import os
import sys
from datetime import UTC, datetime

import boto3
import psycopg
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

STATION_ID = 'KMKE'
HEADERS = {'User-Agent': 'weather-on-aws (https://github.com/yorker78/weather-on-aws)'}
POINT_URL = 'https://api.weather.gov/points/42.955,-87.9044'
OBSERVATIONS_URL = f'https://api.weather.gov/stations/{STATION_ID}/observations?limit=100'
COMPASS =  ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE',
            'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']

def check_environment():
    missing = [n for n in ('DB_USER', 'DB_PASS', 'DB_HOST') if not os.getenv(n)]
    if missing:
        sys.exit(f'Missing: {", ".join(missing)}')

def c_to_f(temp_c):
    if temp_c is None:
        return None
    return (temp_c * 1.8) + 32

def km_to_miles(km):
    if km is None:
        return None
    return km * 0.6214

def mm_to_in(mm):
    if mm is None:
        return None
    return mm / 25.4

def get_cardinal_direction(deg):
    if deg is None:
        return None
    return COMPASS[round(deg / 22.5) % 16]

def fetch(url):
    retry = Retry(total=3, backoff_factor=5, status_forcelist=[500, 502, 503, 504])
    session = requests.Session()
    session.mount('https://', HTTPAdapter(max_retries=retry))
    response = session.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response.json()

def get_forecasts():
    forecast_url = fetch(POINT_URL)['properties']['forecastHourly']
    raw_forecast = fetch(forecast_url)['properties']
    return raw_forecast

def clean_forecasts(raw_forecasts):
    forecasts = []
    for period in raw_forecasts['periods']:
        temperature = period['temperature']
        if period['temperatureUnit'] != 'F':
            raise ValueError(f'Unexpected temperature unit: {period['temperatureUnit']}')
        dewpoint = c_to_f(period['dewpoint']['value'])
        if period['dewpoint']['unitCode'] != 'wmoUnit:degC':
            raise ValueError(f'Unexpected dewpoint unit: {period['dewpoint']['unitCode']}')
        wind_mph = int(period['windSpeed'].split()[-2])
        forecasts.append({
            'station_id': STATION_ID,
            'valid_at': period['startTime'],
            'issued_at': raw_forecasts['updateTime'],
            'temperature_f': temperature,
            'dewpoint_f': dewpoint,
            'humidity_pct': period['relativeHumidity']['value'],
            'wind_mph': wind_mph,
            'wind_direction': period.get('windDirection'),
            'precip_chance_pct': period.get('probabilityOfPrecipitation', {}).get('value')
        })
    return forecasts

def store_forecasts(forecasts):
    db_user = os.getenv('DB_USER')
    db_password = os.getenv('DB_PASS')
    db_host = os.getenv('DB_HOST')
    conn_string = f'postgresql://{db_user}:{db_password}@{db_host}:5432/weather'
    with psycopg.connect(conn_string) as conn, conn.cursor() as cur:
        cur.executemany('''INSERT INTO forecasts
                    (station_id, valid_at, issued_at, temperature_f, dewpoint_f, humidity_pct, wind_mph, wind_direction, precip_chance_pct)
                    VALUES
                    (%(station_id)s, %(valid_at)s, %(issued_at)s, %(temperature_f)s, %(dewpoint_f)s, %(humidity_pct)s, %(wind_mph)s, %(wind_direction)s, %(precip_chance_pct)s)
                    ON CONFLICT DO NOTHING
                    ''', forecasts)

def get_observations():
    return fetch(OBSERVATIONS_URL)

def clean_observations(raw_observations):
    observations = []
    for feature in raw_observations['features']:
        report = feature['properties']
        temperature = c_to_f(report['temperature']['value'])
        if report['temperature']['unitCode'] != 'wmoUnit:degC':
            raise ValueError(f'Unexpected temperature unit: {report['temperature']['unitCode']}')
        dewpoint = c_to_f(report['dewpoint']['value'])
        if report['dewpoint']['unitCode'] != 'wmoUnit:degC':
            raise ValueError(f'Unexpected dewpoint unit: {report['dewpoint']['unitCode']}')
        wind_mph = km_to_miles(report['windSpeed']['value'])
        if report['windSpeed']['unitCode'] != 'wmoUnit:km_h-1':
            raise ValueError(f'Unexpected wind speed unit: {report['windSpeed']['unitCode']}')
        wind_direction = get_cardinal_direction(report['windDirection']['value']) if wind_mph else None
        precip_last_hour_in = mm_to_in(report.get('precipitationLastHour', {}).get('value'))
        if report.get('precipitationLastHour', {}).get('unitCode') not in (None, 'wmoUnit:mm'):
            raise ValueError(f'Unexpected precipitation last hour unit: {report['precipitationLastHour']['unitCode']}')
        observations.append({
            'station_id': STATION_ID,
            'observed_at': report['timestamp'],
            'temperature_f': temperature,
            'dewpoint_f': dewpoint,
            'humidity_pct': report['relativeHumidity']['value'],
            'wind_mph': wind_mph,
            'wind_direction': wind_direction,
            'precip_last_hour_in': precip_last_hour_in
        })
    return observations

def store_observations(observations):
    db_user = os.getenv('DB_USER')
    db_password = os.getenv('DB_PASS')
    db_host = os.getenv('DB_HOST')
    conn_string = f'postgresql://{db_user}:{db_password}@{db_host}:5432/weather'
    with psycopg.connect(conn_string) as conn, conn.cursor() as cur:
        cur.executemany('''INSERT INTO observations
                    (station_id, observed_at, temperature_f, dewpoint_f, humidity_pct, wind_mph, wind_direction, precip_last_hour_in)
                    VALUES
                    (%(station_id)s, %(observed_at)s, %(temperature_f)s, %(dewpoint_f)s, %(humidity_pct)s, %(wind_mph)s, %(wind_direction)s, %(precip_last_hour_in)s)
                    ON CONFLICT DO NOTHING
                    ''', observations)

def store_raw(name, data):
    raw_bucket = os.getenv('RAW_BUCKET')
    if not raw_bucket:
        return
    key = name + '/' + datetime.now(UTC).strftime('%Y/%m/%d/%H%M%S') + '.json'
    body = json.dumps(data)
    s3 = boto3.client('s3', region_name='us-east-2')
    s3.put_object(
        Bucket=raw_bucket,
        Key=key,
        Body=body,
        ContentType='application/json'
    )

def report_success():
    if not os.getenv('RAW_BUCKET'):
        return
    cloudwatch = boto3.client('cloudwatch', region_name='us-east-2')
    cloudwatch.put_metric_data(
        Namespace='Weather',
        MetricData=[{'MetricName':'LoadSucceeded', 'Value':1}]
    )

if __name__ == '__main__':
    check_environment()
    
    raw_forecasts = get_forecasts()
    store_raw('forecasts', raw_forecasts)
    forecasts = clean_forecasts(raw_forecasts)
    store_forecasts(forecasts)
    
    raw_observations = get_observations()
    store_raw('observations', raw_observations)
    observations = clean_observations(raw_observations)
    store_observations(observations)
    
    report_success()