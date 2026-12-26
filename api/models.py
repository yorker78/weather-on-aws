from datetime import datetime

from pydantic import BaseModel


class Health(BaseModel):
    latest: datetime

class Forecast(BaseModel):
    station_id: str
    valid_at: datetime
    issued_at: datetime
    temperature_f: float
    dewpoint_f: float | None = None
    humidity_pct: float | None = None
    wind_mph: float | None = None
    wind_direction: str | None = None
    precip_chance_pct: float | None = None

class Accuracy(BaseModel):
    bucket: str
    num_forecasts: int
    avg_error_magnitude: float
    avg_error: float