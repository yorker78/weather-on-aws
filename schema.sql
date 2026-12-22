-- Imperial units throughout; the loader converts. Original replies are kept in S3.
-- timestamptz stores an exact moment, so Central forecasts and UTC observations compare correctly.

-- One row per hour per issued forecast. Older versions are kept to measure accuracy.
CREATE TABLE IF NOT EXISTS forecasts (
    station_id          text        NOT NULL,  -- the forecast is requested for this station's location
    valid_at            timestamptz NOT NULL,  -- the hour being forecast
    issued_at           timestamptz NOT NULL,  -- updateTime in the API reply
    temperature_f       real        NOT NULL,
    dewpoint_f          real,
    humidity_pct        real,
    wind_mph            real,
    wind_direction      text,  -- 16-point compass; null when calm
    precip_chance_pct   real,
    PRIMARY KEY (station_id, valid_at, issued_at)
);

-- One row per station report. Stations skip readings, so every measurement can be null.
CREATE TABLE IF NOT EXISTS observations (
    station_id          text        NOT NULL,
    observed_at         timestamptz NOT NULL,
    temperature_f       real,
    dewpoint_f          real,
    humidity_pct        real,
    wind_mph            real,
    wind_direction      text,  -- 16-point compass; null when calm
    precip_last_hour_in real,  -- null means not reported, not zero
    PRIMARY KEY (station_id, observed_at)
);
