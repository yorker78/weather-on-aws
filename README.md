# Milwaukee Weather Forecasts on AWS

A simple weather forecast checker and evaluator, live at [weather.billyyork.com](https://weather.billyyork.com).

A forecast can change dozens of times before the hour it's predicting. This service saves every version from the National Weather Service's free API, then checks each one against what the station at Milwaukee's airport actually recorded. The goal is to find out how far in advance a forecast becomes accurate.

| Hours ahead | Average miss | Leans |
|---|---|---|
| 0-6 | 1.6°F | 0.6°F warm |
| 6-12 | 1.7°F | 0.8°F warm |
| 12-24 | 2.0°F | 0.1°F warm |
| 24-48 | 2.0°F | 0.5°F cold |
| 48+ | 2.9°F | 2.4°F cold |

That's 4,126 comparisons, but only four days of weather (December 23-27, 2026), so expect the numbers to move.

I built it to learn AWS on something simple but not trivial. The loader has been running hourly on EC2 since December 22.

## How it works

```mermaid
flowchart LR
    NWS[National Weather Service API] -->|hourly| Loader
    subgraph EC2
        Loader[Python loader] --> DB[(PostgreSQL)]
        DB -->|read-only| API[FastAPI] --> Caddy
    end
    Caddy -->|HTTPS| Browser
    Loader -->|original responses| S3
    Loader -->|check-in| CW[CloudWatch alarm]
    CW -->|3 missed hours| SNS[SNS email]
```

Forecasts are for the top of the hour, but the station reports whenever it wants. `accuracy.sql` uses a `JOIN LATERAL` to pair each forecast with the closest reading within 30 minutes.

## Why it's built this way

**Postgres runs in Docker on the server, not RDS.** I need the server for the loader anyway, so the database costs almost nothing extra. RDS would nearly double a bill of about $18 a month. With years of forecasts I couldn't replace, I'd pay for its backups and recovery.

**The server pulls `main` every hour.** GitHub never needs a way in, so there's no SSH key to store and no SSH port to open. The catch is that a change can take an hour to go live, and GitHub won't know if it breaks there.

**Merging to `main` runs `terraform apply`.** Every pull request has to pass the tests and a Terraform plan first. If something bad still gets through, I revert the commit and Terraform puts AWS back. The data disk is protected from being destroyed, since a revert can't bring data back.

**`bootstrap/` is applied by hand.** It holds the IAM roles and the state bucket. GitHub can't create the role it logs in with, and it shouldn't be able to give itself more access.

## What it doesn't do yet

- **No database backups.** The original responses are in S3, but nothing reloads them yet.
- **Alarm misses scattered failures.** 6 of the first 100 loads I checked stopped partway. The alarm waits for three misses in a row, so it never went off. The server log showed the weather API timing out, probably from requesting at the top of the hour, so the loader now retries timeouts and common 5XX errors up to 3 times, waiting longer between tries.
- **Table changes are manual.** It needs migrations.
- **Accuracy is recalculated on every request.** Once the 30-minute window has passed, the score never changes, so it should be stored.
- **One station.** More would show whether Milwaukee is typical.

## Running it

Create a `.env` file:

```
DB_USER=weather
DB_PASS=anything
RAW_BUCKET=
```

```bash
docker compose up -d --build api caddy
docker compose run --rm --build loader
```

The page is at `localhost`, and the API is at `/api/forecast`, `/api/accuracy` and `/api/health`. Leaving `RAW_BUCKET` blank skips AWS. The tests and their setup are in [`test.yml`](.github/workflows/test.yml).

## How I used Claude

This was a learning project, so I had Claude explain Terraform to me, with less detail as I went, and I wrote every `.tf` file. I also wrote the loader, the accuracy query, the API and most of the tests. Claude wrote the table definitions from my description, the server setup script and hourly job, the web page and its Caddy setup, and the accuracy and edge-case tests. It also reviewed my code and stitched this README together from my answers.
