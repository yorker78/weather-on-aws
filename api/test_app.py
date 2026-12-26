import os
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from app import app
from fastapi.testclient import TestClient
from models import Accuracy, Forecast, Health
from psycopg import Connection
from psycopg.rows import dict_row

HOUR = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)

def hours(n): return HOUR + timedelta(hours=n)
def mins(n): return timedelta(minutes=n)

# station_id, valid_at, issued_at, temperature_f
FORECASTS = [
    {'station_id': 'TEST', 'valid_at': hours(-2), 'issued_at': hours(-5), 'temperature_f': 35.0},  # past hour: the only one accuracy can score
    {'station_id': 'TEST', 'valid_at': hours(1),  'issued_at': hours(-5), 'temperature_f': 40.0},  # future hour, older version
    {'station_id': 'TEST', 'valid_at': hours(1),  'issued_at': hours(-1), 'temperature_f': 38.0},  # same hour, newest version
]

# station_id, observed_at, temperature_f
OBSERVATIONS = [
    {'station_id': 'TEST', 'observed_at': hours(-2) - mins(5),  'temperature_f': 30},    # closest usable reading
    {'station_id': 'TEST', 'observed_at': hours(-2) + mins(20), 'temperature_f': 50},    # in the window, but farther away
    {'station_id': 'TEST', 'observed_at': hours(-2) + mins(2),  'temperature_f': None},  # closest of all, but no temperature
]

STALE_OBSERVATION = {'station_id': 'TEST', 'observed_at': hours(-4), 'temperature_f': 28}  # last reading before the outage
FRESH_OBSERVATION = {'station_id': 'TEST', 'observed_at': hours(0), 'temperature_f': 31}   # first reading after it

@pytest.fixture(name="connection")
def connection_fixture():
    assert os.getenv('DB_USER') == 'test', 'Refusing to wipe a non-test database'
    db_user = os.getenv('DB_USER')
    db_pass = os.getenv('DB_PASS')
    db_host = os.getenv('DB_HOST')
    with psycopg.connect(f'postgresql://{db_user}:{db_pass}@{db_host}:5432/weather', row_factory=dict_row, autocommit=True) as conn:
        conn.execute('TRUNCATE forecasts, observations')
        yield conn

@pytest.fixture(name="client")
def client_fixture(connection):
    client = TestClient(app)
    yield client

@pytest.fixture(name="seed")
def seed_fixture(connection: Connection):
    with connection.cursor() as cur:
        cur.executemany('''
                        INSERT INTO forecasts
                        (station_id, valid_at, issued_at, temperature_f)
                        VALUES
                        (%(station_id)s, %(valid_at)s, %(issued_at)s, %(temperature_f)s)
                        ''', FORECASTS)
        cur.executemany('''
                        INSERT INTO observations
                        (station_id, observed_at, temperature_f)
                        VALUES
                        (%(station_id)s, %(observed_at)s, %(temperature_f)s)
                        ''', OBSERVATIONS)
        yield connection

def insert_forecast(connection, valid_at, issued_at, temperature_f):
    connection.execute('''
                       INSERT INTO forecasts
                       (station_id, valid_at, issued_at, temperature_f)
                       VALUES ('TEST', %s, %s, %s)
                       ''', (valid_at, issued_at, temperature_f))

def insert_observation(connection, observed_at, temperature_f):
    connection.execute('''
                       INSERT INTO observations
                       (station_id, observed_at, temperature_f)
                       VALUES ('TEST', %s, %s)
                       ''', (observed_at, temperature_f))

def test_health_check_empty(client: TestClient):
    response = client.get('/api/health')
    
    assert response.status_code == 503
    assert response.json() == {'detail': 'Database has not received new data for at least 3 hours'}

def test_health_check_stale(client: TestClient, connection: Connection):
    with connection.cursor() as cur:
        cur.execute('''
                    INSERT INTO observations
                    (station_id, observed_at, temperature_f)
                    VALUES
                    (%(station_id)s, %(observed_at)s, %(temperature_f)s)
                    ''', STALE_OBSERVATION)
    response = client.get('/api/health')

    assert response.status_code == 503
    assert response.json() == {'detail': 'Database has not received new data for at least 3 hours'}

def test_health_check_normal(client: TestClient, seed: None):
    response = client.get('/api/health')

    assert response.status_code == 200
    assert Health(**response.json()) == Health(latest=OBSERVATIONS[1]['observed_at'])

def test_health_check_recovered(client: TestClient, connection: Connection):# station_id, observed_at, temperature_f
    with connection.cursor() as cur:
        cur.execute('''
                    INSERT INTO observations
                    (station_id, observed_at, temperature_f)
                    VALUES
                    (%(station_id)s, %(observed_at)s, %(temperature_f)s)
                    ''', STALE_OBSERVATION)
    
    response = client.get('/api/health')

    assert response.status_code == 503
    assert response.json() == {'detail': 'Database has not received new data for at least 3 hours'}

    with connection.cursor() as cur:
        cur.execute('''
                    INSERT INTO observations
                    (station_id, observed_at, temperature_f)
                    VALUES
                    (%(station_id)s, %(observed_at)s, %(temperature_f)s)
                    ''', FRESH_OBSERVATION)

    response = client.get('/api/health')

    assert response.status_code == 200
    assert Health(**response.json()) == Health(latest=FRESH_OBSERVATION['observed_at'])

def test_forecasts_empty(client: TestClient):
    response = client.get('/api/forecast')

    assert response.status_code == 200
    assert response.json() == []

def test_forecasts_normal(client: TestClient, seed: None):
    response = client.get('/api/forecast')

    assert response.status_code == 200
    assert [Forecast(**f) for f in response.json()] == [Forecast(**FORECASTS[2])]

def test_forecast_cutoff(client: TestClient, seed: None):
    # The current hour counts as the first one, so hours=1 stops just before hours(1)
    response = client.get('/api/forecast?hours=1')

    assert response.status_code == 200
    assert response.json() == []

    response = client.get('/api/forecast?hours=2')

    assert response.status_code == 200
    assert [Forecast(**f) for f in response.json()] == [Forecast(**FORECASTS[2])]

@pytest.mark.parametrize('bad_hours', ['0', '169', 'abc'])
def test_forecast_bad_input(client: TestClient, bad_hours: str):
    response = client.get(f'/api/forecast?hours={bad_hours}')

    assert response.status_code == 422

def test_forecast_order(client: TestClient, connection: Connection):
    with connection.cursor() as cur:
        cur.executemany('''
                        INSERT INTO forecasts
                        (station_id, valid_at, issued_at, temperature_f)
                        VALUES
                        (%(station_id)s, %(valid_at)s, %(issued_at)s, %(temperature_f)s)
                        ''', [
                            {'station_id': 'TEST', 'valid_at': hours(3), 'issued_at': hours(-5), 'temperature_f': 35.0},
                            {'station_id': 'TEST', 'valid_at': hours(2), 'issued_at': hours(-5), 'temperature_f': 35.0},
                            {'station_id': 'TEST', 'valid_at': hours(1), 'issued_at': hours(-5), 'temperature_f': 35.0}
                        ])

    response = client.get('/api/forecast')

    assert response.status_code == 200
    assert [Forecast(**f) for f in response.json()] == [
        Forecast(station_id='TEST', valid_at=hours(1), issued_at=hours(-5), temperature_f=35.0),
        Forecast(station_id='TEST', valid_at=hours(2), issued_at=hours(-5), temperature_f=35.0),
        Forecast(station_id='TEST', valid_at=hours(3), issued_at=hours(-5), temperature_f=35.0),
        ]

def test_accuracy_empty(client: TestClient):
    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert response.json() == []

def test_accuracy_normal(client: TestClient, seed: None):
    # Only the past forecast (35) is scored, against the closest reading with a temperature (30)
    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert response.json() == [{'bucket': '0-6', 'num_forecasts': 1, 'avg_error_magnitude': 5.0, 'avg_error': 5.0}]

def test_accuracy_cancelling_error(client: TestClient, connection: Connection):
    # One forecast 5 too warm and one 5 too cold: off by 5 on average, but leaning neither way
    insert_forecast(connection, valid_at=hours(-4), issued_at=hours(-5), temperature_f=35)
    insert_observation(connection, observed_at=hours(-4), temperature_f=30)
    insert_forecast(connection, valid_at=hours(-2), issued_at=hours(-5), temperature_f=25)
    insert_observation(connection, observed_at=hours(-2), temperature_f=30)

    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert response.json() == [{'bucket': '0-6', 'num_forecasts': 2, 'avg_error_magnitude': 5.0, 'avg_error': 0.0}]

def test_accuracy_bucket_edge(client: TestClient, connection: Connection):
    # Exactly 6 hours ahead belongs in 6-12, not 0-6
    insert_forecast(connection, valid_at=hours(-2), issued_at=hours(-8), temperature_f=35)
    insert_observation(connection, observed_at=hours(-2), temperature_f=30)

    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert [row['bucket'] for row in response.json()] == ['6-12']

def test_accuracy_no_recent_reading(client: TestClient, connection: Connection):
    # The only reading is 45 minutes away, outside the 30-minute window
    insert_forecast(connection, valid_at=hours(-2), issued_at=hours(-5), temperature_f=35)
    insert_observation(connection, observed_at=hours(-2) - mins(45), temperature_f=30)

    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert response.json() == []

def test_accuracy_not_real_forecast(client: TestClient, connection: Connection):
    # Issued an hour after the hour it describes, so it isn't a prediction
    insert_forecast(connection, valid_at=hours(-2), issued_at=hours(-1), temperature_f=35)
    insert_observation(connection, observed_at=hours(-2), temperature_f=30)

    response = client.get('/api/accuracy')

    assert response.status_code == 200
    assert response.json() == []
