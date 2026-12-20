# Snowflake LangGraph Agent

A Streamlit + LangGraph natural-language data analyst application that queries Snowflake (`ECOMMERCE_DB.SALES.ORDERS`) and uploaded CSV files using read-only SQL, with automatic offline SQLite fallback when Groq or Snowflake is unavailable.

## Features

- **Natural-Language to SQL (LangGraph + Groq)**: Uses a compiled `StateGraph` (`agent_core` -> `assistant` -> `tools`) to inspect schemas and run read-only `SELECT` queries.
- **Read-Only SQL Guardrails**: Blocks mutating statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `MERGE`, `GRANT`, `REVOKE`, `COPY`, `PUT`, `REMOVE`).
- **CSV Upload Mode**: Loads any uploaded CSV into an in-memory SQLite table (`load_csv_to_sqlite`) with automatic type inference (`INT`, `REAL`, `TEXT`).
- **Offline Fallback**: Includes `run_offline_agent` and `run_csv_offline` backed by in-memory SQLite so the UI works even without live API/database connectivity.
- **Interactive Workflow View**: Displays live LangGraph execution steps in the Streamlit UI.

## Prerequisites

- Python 3.12+ (or the included `.venv-agent` conda/virtual environment)
- A `.env` file in the project root with:
  - `GROQ_API_KEY`
  - `SNOWFLAKE_ACCOUNT`
  - `SNOWFLAKE_USER`
  - `SNOWFLAKE_PASSWORD`
  - `SNOWFLAKE_WAREHOUSE`
  - `SNOWFLAKE_DATABASE` (e.g. `ECOMMERCE_DB`)
  - `SNOWFLAKE_SCHEMA` (e.g. `SALES`)
  - `SNOWFLAKE_ROLE`

## Quick Start (Windows)

Double-click `run_app.bat` (or run it from Command Prompt):

```bat
run_app.bat
```

This starts the Streamlit server on `http://localhost:4444` and automatically opens the app in your default browser.

### Manual Launch

```powershell
.\.venv-agent\python.exe -m streamlit run app.py --server.port 4444 --browser.gatherUsageStats false
```

## Database Setup

To initialize the `ECOMMERCE_DB.SALES.ORDERS` table and seed sample rows in Snowflake:

```powershell
.\.venv-agent\python.exe setup_db.py
```

To verify your Snowflake connection:

```powershell
.\.venv-agent\python.exe snowflake_connection.py
```

## Running Tests

Run the unit test suite using Python's built-in `unittest` runner:

```powershell
.\.venv-agent\python.exe -m unittest discover -s tests -v
```
