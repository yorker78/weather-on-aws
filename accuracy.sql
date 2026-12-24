WITH errors AS (
    SELECT
        extract(epoch from f.valid_at - f.issued_at) / 3600 AS hours_ahead,
        (f.temperature_f - o.temperature_f) AS temp_error
    FROM forecasts f 
    JOIN LATERAL (
        SELECT * 
        FROM observations o
        WHERE abs(extract(epoch from o.observed_at - f.valid_at)) < 1800
        AND temperature_f IS NOT NULL
        AND o.station_id = f.station_id
        ORDER BY abs(extract(epoch from o.observed_at - f.valid_at))
        LIMIT 1
    ) o ON true
    WHERE f.valid_at >= f.issued_at
)
SELECT 
    CASE
        WHEN hours_ahead < 6 THEN '0-6' 
        WHEN hours_ahead < 12 THEN '6-12'
        WHEN hours_ahead < 24 THEN '12-24'
        WHEN hours_ahead < 48 THEN '24-48'
        ELSE '48+'
    END AS bucket,
    count(*) AS num_forecasts,
    round(avg(abs(temp_error))::numeric, 1) as avg_error_magnitude,
    round(avg(temp_error)::numeric, 1) as avg_error
FROM errors
GROUP BY bucket
ORDER BY min(hours_ahead);