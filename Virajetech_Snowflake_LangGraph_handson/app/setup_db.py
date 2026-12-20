"""Run sql/data.sql in Snowflake to create the tables, rows and view."""

from pathlib import Path

from snowflake_connection import connection_settings, snowflake

DATA_SQL = Path(__file__).resolve().parent.parent / "sql" / "data.sql"


def main() -> None:
    settings = connection_settings()
    # The database may not exist yet, so do not select it at login.
    settings.pop("database")
    settings.pop("schema")
    conn = snowflake.connector.connect(**settings)
    try:
        conn.execute_string(DATA_SQL.read_text(encoding="utf-8"))
        print("Done. Tables and view are ready in ECOMMERCE_DB.SALES.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
