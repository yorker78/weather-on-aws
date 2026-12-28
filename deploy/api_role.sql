-- The API's login: it can read the two tables and nothing else. Safe to run again.
\getenv password API_DB_PASS
SELECT 'CREATE ROLE weather_api LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'weather_api') \gexec
ALTER ROLE weather_api PASSWORD :'password';
ALTER ROLE weather_api SET statement_timeout = '5s';
GRANT SELECT ON forecasts, observations TO weather_api;
