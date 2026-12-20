# Project Structure

```text
02 Snowflake Hands-on Project/
├── app.py                        # Streamlit web UI, workflow diagram, chat & CSV upload tabs
├── agent.py                      # LangGraph StateGraph agent, SQL tools, CSV-to-SQLite loader, offline fallbacks
├── snowflake_connection.py       # Snowflake connector helper (get_connection) and CLI connection check
├── setup_db.py                   # Executes data.sql against Snowflake to create and seed ORDERS table
├── data.sql                      # DDL and sample INSERT statements for ECOMMERCE_DB.SALES.ORDERS
├── orders_new.csv                # Sample CSV dataset for testing CSV upload mode
├── run_app.bat                   # Windows one-click launcher (starts Streamlit & opens browser)
├── README.md                     # Setup, usage, and testing documentation
├── STRUCTURE.md                  # Repository file and architecture overview
├── Snowflake_LangGraph_Agent.pptx# Project presentation deck
├── tests/
│   └── test_agent.py             # Unit tests for formatting, CSV ingestion, offline fallback, SQL guardrails
├── .env                          # Environment variables (Snowflake & Groq credentials, gitignored)
├── .env copy                     # Template/backup environment file
└── .gitignore                    # Git ignore rules (.env, .venv-agent/, __pycache__/)
```

## Architecture Overview

1. **UI Layer (`app.py`)**:
   - Renders the Streamlit interface (`Snowflake LangGraph Agent`) with an animated LangGraph workflow diagram.
   - Supports querying Snowflake (`ECOMMERCE_DB.SALES`) and uploading CSV files.
2. **Agent Layer (`agent.py`)**:
   - `build_agent` / `build_csv_agent`: Compiles a LangGraph `StateGraph` with `agent_core`, `assistant`, and `tools` nodes.
   - `get_table_schema` & `run_read_only_sql`: Tools exposed to the LLM with regex-based mutation blocking (`_MUTATING_SQL`).
   - `load_csv_to_sqlite`: Converts uploaded CSV bytes into a typed in-memory SQLite table.
   - `run_offline_agent` & `run_csv_offline`: Local SQLite fallbacks when Groq/Snowflake is unavailable.
3. **Data & Connection Layer (`snowflake_connection.py`, `setup_db.py`, `data.sql`)**:
   - Reads credentials from `.env` via `python-dotenv` and connects using `snowflake-connector-python`.
4. **Testing (`tests/test_agent.py`)**:
   - Validates table formatting/parsing, CSV ingestion, offline query handling, read-only SQL enforcement, and model ranking.
