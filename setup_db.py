from pathlib import Path
import os
import snowflake.connector
from dotenv import load_dotenv

load_dotenv(override=True)


def main():
    """Execute data.sql against Snowflake to create ECOMMERCE_DB.SALES.ORDERS."""
    sql_text = Path("data.sql").read_text(encoding="utf-8")
    conn = snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        role=os.getenv("SNOWFLAKE_ROLE"),
    )
    try:
        cursors = conn.execute_string(sql_text)
        print("Executed data.sql successfully!")
        for cur in cursors:
            if cur.description:
                for row in cur.fetchall():
                    print(row)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
