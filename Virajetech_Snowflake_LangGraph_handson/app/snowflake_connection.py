import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv(override=True)


def connection_settings() -> dict:
    """Read Snowflake settings from .env. Use a key file if one is set."""
    settings = {
        name: os.getenv(f"SNOWFLAKE_{name.upper()}")
        for name in ("account", "user", "warehouse", "database", "schema", "role")
    }
    key_file = os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE")
    if key_file:
        settings["authenticator"] = "SNOWFLAKE_JWT"
        settings["private_key_file"] = key_file
    else:
        # A programmatic access token (PAT) also goes here.
        settings["password"] = os.getenv("SNOWFLAKE_PASSWORD")
    return settings


def get_connection():
    return snowflake.connector.connect(
        **connection_settings(), login_timeout=10, network_timeout=30
    )


def test_connection():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                CURRENT_DATABASE(),
                CURRENT_SCHEMA(),
                CURRENT_WAREHOUSE(),
                CURRENT_USER()
        """)

        print("Snowflake connection successful!")
        print("Connection details:", cursor.fetchone())

        cursor.execute("""
            SELECT *
            FROM ECOMMERCE_DB.SALES.ORDER_DETAILS
        """)

        rows = cursor.fetchall()

        print("\nOrders retrieved from Snowflake:")
        for row in rows:
            print(row)

        print("\nTotal orders:", len(rows))

        cursor.close()

    except Exception as error:
        print("Connection failed:", error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_connection()
