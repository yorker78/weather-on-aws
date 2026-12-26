import pytest

from loader import (
    c_to_f,
    clean_forecasts,
    clean_observations,
    get_cardinal_direction,
    km_to_miles,
    mm_to_in,
)


def make_forecast():
    return {
            'updateTime': '2026-12-22T01:41:27+00:00',
            'periods': [
                {
                    'startTime': '2026-12-21T20:00:00-06:00',
                    'temperature': 32,
                    'temperatureUnit': 'F',
                    'dewpoint': {
                        'unitCode': 'wmoUnit:degC',
                        'value': 10,
                    },
                    'relativeHumidity': {
                        'value': 79
                    },
                    'windSpeed': '15 mph',
                    'windDirection': 'SE',
                    'probabilityOfPrecipitation': {
                        'value': 50
                    }
                }
            ]
        }

def make_observation():
    return {
            'features': [{
                'properties': {
                    'timestamp': '2026-12-21T20:00:00-06:00',
                    'temperature': {
                        'unitCode': 'wmoUnit:degC',
                        'value': 0,
                    },
                    'dewpoint': {
                        'unitCode': 'wmoUnit:degC',
                        'value': 10,
                    },
                    'relativeHumidity': {
                        'value': 50
                    },
                    'windSpeed': {
                        'unitCode': 'wmoUnit:km_h-1',
                        'value': 25.92
                    },
                    'windDirection': {
                        'unitCode': 'wmoUnit:degree_(angle)',
                        'value': 130,
                    },
                    'precipitationLastHour': {
                        'unitCode': 'wmoUnit:mm',
                        'value': 25.4
                    }
                }
            }]
        }

def test_c_to_f_normal():
    assert round(c_to_f(6), 1) == 42.8

def test_c_to_f_none():
    assert c_to_f(None) is None

def test_get_cardinal_direction_normal():
    assert get_cardinal_direction(22.5) == 'NNE'

def test_get_cardinal_direction_loop():
    assert get_cardinal_direction(359) == 'N'

def test_get_cardinal_direction_bva():
    assert get_cardinal_direction(11.25) == 'N'
    assert get_cardinal_direction(11.26) == 'NNE'

def test_mm_to_in_normal():
    assert mm_to_in(25.4) == 1

def test_mm_to_in_none():
    assert mm_to_in(None) is None

def test_km_to_miles_normal():
    assert round(km_to_miles(1.609),1) == 1.0

def test_km_to_miles_none():
    assert km_to_miles(None) is None

def test_clean_forecasts_wrong_temp_unit():
    raw_forecast = make_forecast()
    raw_forecast['periods'][0]['temperatureUnit'] = 'C'
    with pytest.raises(ValueError):
        clean_forecasts(raw_forecast)

def test_clean_forecasts_wrong_dewpoint_unit():
    raw_forecast = make_forecast()
    raw_forecast['periods'][0]['dewpoint']['unitCode'] = 'wmoUnit:degF'
    with pytest.raises(ValueError):
        clean_forecasts(raw_forecast)

def test_clean_forecasts_normal():
    raw_forecast = make_forecast()
    forecast = clean_forecasts(raw_forecast)
    assert forecast[0]['station_id'] == 'KMKE'
    assert forecast[0]['valid_at'] == '2026-12-21T20:00:00-06:00'
    assert forecast[0]['issued_at'] == '2026-12-22T01:41:27+00:00'
    assert forecast[0]['temperature_f'] == 32
    assert forecast[0]['dewpoint_f'] == 50
    assert forecast[0]['humidity_pct'] == 79
    assert forecast[0]['wind_mph'] == 15
    assert forecast[0]['wind_direction'] == 'SE'
    assert forecast[0]['precip_chance_pct'] == 50

def test_clean_forecasts_dry():
    raw_forecast = make_forecast()
    del raw_forecast['periods'][0]['probabilityOfPrecipitation']
    forecast = clean_forecasts(raw_forecast)
    assert forecast[0]['station_id'] == 'KMKE'
    assert forecast[0]['valid_at'] == '2026-12-21T20:00:00-06:00'
    assert forecast[0]['issued_at'] == '2026-12-22T01:41:27+00:00'
    assert forecast[0]['temperature_f'] == 32
    assert forecast[0]['dewpoint_f'] == 50
    assert forecast[0]['humidity_pct'] == 79
    assert forecast[0]['wind_mph'] == 15
    assert forecast[0]['wind_direction'] == 'SE'
    assert forecast[0]['precip_chance_pct'] is None

def test_clean_forecasts_calm():
    raw_forecast = make_forecast()
    raw_forecast['periods'][0]['windSpeed'] = '0 mph'
    del raw_forecast['periods'][0]['windDirection']
    forecast = clean_forecasts(raw_forecast)
    assert forecast[0]['station_id'] == 'KMKE'
    assert forecast[0]['valid_at'] == '2026-12-21T20:00:00-06:00'
    assert forecast[0]['issued_at'] == '2026-12-22T01:41:27+00:00'
    assert forecast[0]['temperature_f'] == 32
    assert forecast[0]['dewpoint_f'] == 50
    assert forecast[0]['humidity_pct'] == 79
    assert forecast[0]['wind_mph'] == 0
    assert forecast[0]['wind_direction'] is None
    assert forecast[0]['precip_chance_pct'] == 50

def test_clean_forecasts_variable_wind():
    raw_forecast = make_forecast()
    raw_forecast['periods'][0]['windSpeed'] = '10 to 15 mph'
    forecast = clean_forecasts(raw_forecast)
    assert forecast[0]['station_id'] == 'KMKE'
    assert forecast[0]['valid_at'] == '2026-12-21T20:00:00-06:00'
    assert forecast[0]['issued_at'] == '2026-12-22T01:41:27+00:00'
    assert forecast[0]['temperature_f'] == 32
    assert forecast[0]['dewpoint_f'] == 50
    assert forecast[0]['humidity_pct'] == 79
    assert forecast[0]['wind_mph'] == 15
    assert forecast[0]['wind_direction'] == 'SE'
    assert forecast[0]['precip_chance_pct'] == 50

def test_clean_observations_wrong_temp_unit():
    raw_observation = make_observation()
    raw_observation['features'][0]['properties']['temperature']['unitCode'] = 'wmoUnit:degF'
    with pytest.raises(ValueError):
        clean_observations(raw_observation)


def test_clean_observations_wrong_dewpoint_unit():
    raw_observation = make_observation()
    raw_observation['features'][0]['properties']['dewpoint']['unitCode'] = 'wmoUnit:degF'
    with pytest.raises(ValueError):
        clean_observations(raw_observation)


def test_clean_observations_wrong_wind_unit():
    raw_observation = make_observation()
    raw_observation['features'][0]['properties']['windSpeed']['unitCode'] = 'wmoUnit:miles_h-1'
    with pytest.raises(ValueError):
        clean_observations(raw_observation)


def test_clean_observations_wrong_precip_unit():
    raw_observation = make_observation()
    raw_observation['features'][0]['properties']['precipitationLastHour']['unitCode'] = 'wmoUnit:in'
    with pytest.raises(ValueError):
        clean_observations(raw_observation)

def test_clean_observations_normal():
    raw_observation = make_observation()
    observation = clean_observations(raw_observation)
    assert observation[0]['station_id'] == 'KMKE'
    assert observation[0]['observed_at'] == '2026-12-21T20:00:00-06:00'
    assert observation[0]['temperature_f'] == 32
    assert observation[0]['dewpoint_f'] == 50
    assert observation[0]['humidity_pct'] == 50
    assert observation[0]['wind_mph'] == 16.106688
    assert observation[0]['wind_direction'] == 'SE'
    assert observation[0]['precip_last_hour_in'] == 1

def test_clean_observations_dry():
    raw_observation = make_observation()
    del raw_observation['features'][0]['properties']['precipitationLastHour']
    observation = clean_observations(raw_observation)
    assert observation[0]['station_id'] == 'KMKE'
    assert observation[0]['observed_at'] == '2026-12-21T20:00:00-06:00'
    assert observation[0]['temperature_f'] == 32
    assert observation[0]['dewpoint_f'] == 50
    assert observation[0]['humidity_pct'] == 50
    assert observation[0]['wind_mph'] == 16.106688
    assert observation[0]['wind_direction'] == 'SE'
    assert observation[0]['precip_last_hour_in'] is None

def test_clean_observations_calm():
    raw = make_observation()
    raw['features'][0]['properties']['windSpeed']['value'] = 0
    raw['features'][0]['properties']['windDirection']['value'] = 0
    assert clean_observations(raw)[0]['wind_direction'] is None