# eftweb

EFTweb uses Flask for its API, Vue for its frontend, and the integrated
`easyfrenchtax/` package for tax calculations.

## Setup

Install Python dependencies with `uv sync --locked --dev`. Install frontend
dependencies with `cd frontend && pnpm install --frozen-lockfile`.

Run `just run` to start the backend and frontend development servers, or run
`just server` and `just frontend-dev` separately. The API listens on port 5001
and the frontend development server proxies `/api` requests to it.

## Database updates

Back up the existing database before applying migrations. The legacy cleanup
migration permanently drops old project and stock tables and their records.
Downgrading recreates empty tables. Restore a backup to recover discarded data.

Run `FLASK_APP=launcher.py uv run flask db upgrade` to apply migrations.

## Configuration

Copy `.env.example` to `.env` and set `ALPHAVANTAGE_API_KEY` for stock quotes.
An existing environment variable takes precedence over the file.

The backend loads `app/tax_parameters.toml` at startup. Set
`TAX_PARAMETERS_FILE` to select another TOML file. Sections are indexed by
filing year. Restart backend workers after changing the file. Invalid or missing
files prevent startup.
