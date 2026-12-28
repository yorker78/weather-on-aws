import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Query
from models import Accuracy, Forecast, Health
from psycopg.rows import dict_row

ACCURACY_SQL = Path(__file__).with_name('accuracy.sql').read_text()

app = FastAPI()

def check_environment():
    missing = [n for n in ('DB_USER', 'DB_PASS', 'DB_HOST') if not os.getenv(n)]
    if missing:
        sys.exit(f'Missing: {", ".join(missing)}')

check_environment()

def get_conn_string():
    db_user = os.getenv('DB_USER')
    db_pass = os.getenv('DB_PASS')
    db_host = os.getenv('DB_HOST')
    return f'postgresql://{db_user}:{db_pass}@{db_host}:5432/weather'

@app.get('/api/health')
def health() -> Health:
    conn_string = get_conn_string()
    with psycopg.connect(conn_string, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute('''
                    SELECT max(observed_at) as latest
                    FROM observations;
                    ''')
        latest = cur.fetchone()['latest']
        if latest is None or datetime.now(UTC) - latest >= timedelta(hours=3):
            raise HTTPException(status_code=503, detail='Database has not received new data for at least 3 hours')
        return {'latest': latest}

@app.get('/api/forecast')
def forecast(hours: int = Query(48, ge=1, le=168)) -> list[Forecast]:
    conn_string = get_conn_string()
    with psycopg.connect(conn_string, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute('''
                    SELECT * 
                    FROM forecasts f
                    WHERE issued_at = (SELECT max(issued_at) FROM forecasts)
                    AND valid_at >= date_trunc('hour', now())
                    AND valid_at < date_trunc('hour', now() + %(hours)s * interval '1 hour')
                    ORDER BY f.valid_at;
                    ''', {'hours': hours})
        return cur.fetchall()

@app.get('/api/accuracy')
def accuracy() -> list[Accuracy]:
    conn_string = get_conn_string()
    with psycopg.connect(conn_string, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(ACCURACY_SQL)
        return cur.fetchall()