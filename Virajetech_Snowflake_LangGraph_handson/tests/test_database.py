"""Database tests: tables, keys, totals. Uses a local SQLite copy of sql/data.sql."""

import csv
from pathlib import Path

import agent
import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def db():
    conn = agent.create_offline_db()
    yield conn
    conn.close()


def one(db, sql):
    return db.execute(sql).fetchone()[0]


def test_row_counts(db):
    counts = [one(db, f"SELECT COUNT(*) FROM {t}") for t in ("CUSTOMERS", "PRODUCTS", "ORDERS")]
    assert counts == [5, 6, 10]


def test_every_order_has_a_customer_and_a_product(db):
    assert one(db, "SELECT COUNT(*) FROM ORDER_DETAILS") == 10


def test_order_ids_are_unique(db):
    assert one(db, "SELECT COUNT(DISTINCT ORDER_ID) FROM ORDERS") == 10


def test_totals_match_the_lab(db):
    assert one(db, "SELECT SUM(QUANTITY * PRICE) FROM ORDER_DETAILS") == 208600
    assert one(db, "SELECT SUM(QUANTITY) FROM ORDERS") == 16


def test_script_is_safe_to_run_again():
    text = (ROOT / "sql" / "data.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS" not in text
    assert text.count("CREATE OR REPLACE TABLE") == 3


def test_new_csv_rows_point_to_real_records(db):
    with open(ROOT / "orders_new.csv", newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            sql = "SELECT COUNT(*) FROM {} WHERE {} = ?"
            for table, key in (("CUSTOMERS", "CUSTOMER_ID"), ("PRODUCTS", "PRODUCT_ID")):
                assert db.execute(sql.format(table, key), (row[key],)).fetchone()[0] == 1


def test_offline_answers_use_the_same_data():
    assert "208,600" in agent.run_offline_agent("total revenue")[0]
    assert "**Laptop**" in agent.run_offline_agent("which product has the highest revenue")[0]
    assert "**Headphones**" in agent.run_offline_agent("top product by quantity")[0]
    assert "ORDER_DETAILS" in agent.run_offline_agent("what tables exist")[0]
    assert "few questions" in agent.run_offline_agent("hello")[0]
    assert agent.get_kpi_summary("Offline Demo")["metric_value"] == "208,600"
