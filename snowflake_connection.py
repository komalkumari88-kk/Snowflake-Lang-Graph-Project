
import os
import snowflake.connector
from dotenv import load_dotenv

load_dotenv(override=True)


def get_connection():
    return snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA"),
        role=os.getenv("SNOWFLAKE_ROLE"),
        login_timeout=5,
        network_timeout=5,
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
            FROM ECOMMERCE_DB.SALES.ORDERS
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
