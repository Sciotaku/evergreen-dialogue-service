# Evergreen Python Backend (FastAPI)

Lightweight FastAPI backend for Evergreen. Includes endpoints for dialogue ingestion/parsing, integrations with external services (OpenAI, Firebase), and several utility scripts for feature engineering.


## Running Locally
1. Activate your virtualenv if needed
```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# or: .venv\Scripts\activate  # Windows
```
2. Install dependencies:
```bash
pip install -r requirements.txt
   ```
3. Ensure env vars are configured in hosting environment:
- DATABASE_URL
- OPENAI_API_KEY
- GOOGLE_CLOUD_PROJECT     (see notes below)

### Local Firebase/GCP setup
If you plan to use Firebase / Google Cloud services locally you will usually need [Application Default Credentials (ADC)](https://cloud.google.com/docs/authentication/external/set-up-adc). Do this early during local setup:
```bash
gcloud auth application-default login
```
Alternatively provide a service account:
- Set FIREBASE_SERVICE_ACCOUNT_PATH=/path/to/service-account.json
- Or set FIREBASE_PRIVATE_KEY and FIREBASE_CLIENT_EMAIL environment variables.

4. Start dev server:
```bash
python3 run.py
   ```

## Deployment to Render

Follow [these docs](https://docs.render.com/deploy-fastapi) for reference.

1. Create a new `Web Service` on Render, and give Render permission to access your backend repo.

2. Provide the following values during service creation:

- Runtime: Python
- Build Command: `pip install -r requirements.txt`
- Start Command	`uvicorn app.main:app --host 0.0.0.0 --port $PORT`

- Set environmental variables.

### Environment

Create a `.env` file at repository root (or export env vars):

### Required env variables
- `DATABASE_URL` — PostgreSQL connection string (e.g. postgres://user:pass@host:port/db). See below for instructions on how to set up PostgreSQL database on Render.
- `OPENAI_API_KEY` — OpenAI API key (used by integrations)
- `GOOGLE_CLOUD_PROJECT` — Google Cloud project ID used by Firebase/Cloud integrations (e.g. GOOGLE_CLOUD_PROJECT="dartmouth-flourishing-project")
- `FIREBASE_SERVICE_ACCOUNT_PATH` — the name of the JSON (e.g. service-account.json). 

### Firebase / Google credentials (options)
The app initializes Firebase Admin SDK using one of these approaches. Provide at least one method appropriate for your environment:
- `FIREBASE_SERVICE_ACCOUNT_PATH` — Path to local service account JSON file (e.g. service-account.json). You may get that JSON [here](https://docs.cloud.google.com/iam/docs/keys-create-delete#creating), then upload it to Render under ´Secret Files´ in the dashboard.
- `FIREBASE_PRIVATE_KEY` and `FIREBASE_CLIENT_EMAIL` — Service account fields provided via environment variables (the private key may contain '\n' which will be converted to newlines)
- If neither is provided and the app runs on GCP, default credentials will be used automatically

### Optional env variables
- `API_BASE_URL` — optional custom OpenAI-compatible base URL (e.g. https://chat.dartmouth.edu/api). If not set, defaults to OpenAI's URL.
- `OPENAI_MODEL` — optional model name to use for OpenAI/LLM calls (defaults to gpt-5-mini if not set)
- `BYPASS_DOMAIN_RESTRICTION` — Set to `true` to allow non-@dartmouth.edu email addresses to register (default: `false`). Use with caution in production.
- `SERVICE_ACCOUNT_WHITELIST` — Comma-separated list of service account emails allowed to bypass domain restrictions and auto-promote to admin role. Example: `SERVICE_ACCOUNT_WHITELIST="firebase-***@****.iam.gserviceaccount.com"`. Service accounts in this list will automatically be granted admin access upon registration.
-(test/.env) `FIREBASE_API_KEY` — Firebase Web API Key, required for server-side scripts that need to exchange custom tokens for ID tokens. Find it in Firebase Console > Project Settings > General > Web API Key.
- `PORT`
- `ENVIRONMENT`
## API
- Base path: /api/v1 (Example: http://localhost:8000/api/v1)
- API docs: http://localhost:8000/docs

## Database
- This project uses SQLAlchemy models in `app/models`.
- Ensure DATABASE_URL is set in `.env` and points to a reachable Postgres instance.

## OpenAI integration/LLM provider
- The app reads `OPENAI_API_KEY` (and `API_BASE_URL` if using a compatible hosted model).
- See `app/integrations/openai.py` for the client usage and prompts.


## Deployment
- Example Render/hosted commands:
  - Build: pip install -r requirements.txt
  - Start: uvicorn app.main:app --host 0.0.0.0 --port $PORT
- Ensure env vars (DATABASE_URL, OPENAI_API_KEY) are configured in hosting environment.

## Troubleshooting
- If OpenAI responses are failing, check API key and optionally API_BASE_URL for custom api providers.
- If you see Firebase token verification errors like:
  - Token verification error: Your default credentials were not found. To set up Application Default Credentials, see https://cloud.google.com/docs/authentication/external/set-up-adc for more information.
  - HTTPException: 401 - Authentication failed.
  Then fix by one of the following:
  - Use Google ADC (recommended for local dev): run `gcloud auth application-default login` and ensure GOOGLE_CLOUD_PROJECT is set to your project ID.
  - Provide a local service account JSON and set FIREBASE_SERVICE_ACCOUNT_PATH=/path/to/service-account.json.
  - Provide service account fields via env vars: FIREBASE_PRIVATE_KEY and FIREBASE_CLIENT_EMAIL (the private key may include `\n` which will be converted to newlines by the app).
  See: https://cloud.google.com/docs/authentication/external/set-up-adc

## Project Structure (high level)
- app/main.py — FastAPI app factory / entry
- app/api/ — Routers and endpoints
- app/models/ — SQLAlchemy models
- app/services/ — Business logic / DB interactions
- app/functions/ — Utility helpers (parsers, DB session)
- app/integrations/ — External service clients
- app/scripts/ — Data processing/feature-engineering scripts
- test/ — Simple test scripts

## Setting up PostgreSQL on Render (minimal)

1. In the Render dashboard, go to "Databases" → "New Database" → choose "PostgreSQL". Pick a plan, region and a database name and create the database.
2. After creation, open the database page, Info, and Connections; copy the provided 'External Database URL' which should look like `postgres://user:password@host:port/dbname`.
3. In your Web Service settings (the service running FastAPI) add an environment variable named `DATABASE_URL` and paste the connection string as its value. This makes the DB available to your app at runtime.
