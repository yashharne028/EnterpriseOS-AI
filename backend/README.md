# EnterpriseOS AI — Backend

Backend infrastructure for the EnterpriseOS AI Multi-Agent
Corporate Workflow Engine.

## Technology Stack

- Python 3.12+
- FastAPI
- Uvicorn
- Supabase PostgreSQL
- Psycopg 3
- Pydantic v2
- Pytest

## Installation

Navigate to the backend directory.

```powershell
cd backend
```

Create a virtual environment.

```powershell
python -m venv .venv
```

Activate the environment.

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies.

```powershell
python -m pip install -r requirements.txt
```

## Environment Configuration

Copy .env.example to .env and configure the required values.

```powershell
Copy-Item .env.example .env
```

Set DATABASE_URL using your Supabase PostgreSQL connection string.

Never commit credentials to GitHub.

## Run Backend

```powershell
python -m uvicorn app.main:app --reload
```

## API Documentation

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/api/v1/health

## Run Tests

```powershell
python -m pytest -v
```

## Verify Database Connectivity

```powershell
python -m app.db.connection
```

## Current Implementation

- FastAPI application initialization
- Environment-based configuration
- Versioned API routing
- Health-check endpoint
- PostgreSQL connectivity
- Automated API tests
- Database migration directory