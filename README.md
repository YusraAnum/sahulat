# Sahulat
Home service booking requests with status tracking.

Built with FastAPI, SQLAlchemy and plain HTML/JavaScript. It uses fixed rules, not an AI model.

## Run
    pip install -r requirements.txt
    ADMIN_KEY=choose-a-long-secret uvicorn app:api --reload
Open http://127.0.0.1:8000. Windows PowerShell: `$env:ADMIN_KEY="choose-a-long-secret"` first.

## Deploy (Render)
Create a Blueprint from this repo, then set `ADMIN_KEY` and `DATABASE_URL` (hosted Postgres).
Without `DATABASE_URL` it uses a local SQLite file, which a free host can erase.
