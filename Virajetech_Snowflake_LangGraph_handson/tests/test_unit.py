"""Unit tests: one function at a time. No cloud calls."""

import agent
import pytest
import snowflake_connection as sc


def test_format_and_parse_round_trip():
    text = agent._format_rows(["CITY", "TOTAL"], [("Delhi", 60000)])
    assert agent.parse_table_output(text) == (["CITY", "TOTAL"], [["Delhi", "60000"]])


def test_format_empty_and_bad_text():
    assert agent._format_rows(["ID"], []) == "ID\n(0 rows)"
    assert agent.parse_table_output("Just a sentence.") is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "select * from ORDERS;",
        "WITH a AS (SELECT 1) SELECT * FROM a",
        "SELECT * FROM ORDERS WHERE ORDER_STATUS = 'Delete requested'",
    ],
)
def test_guardrail_allows_reads(sql):
    assert agent.is_read_only(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM ORDERS",
        "DROP TABLE ORDERS",
        "UPDATE ORDERS SET QUANTITY = 0",
        "SELECT 1; DROP TABLE ORDERS",
        "CALL my_procedure()",
        "EXECUTE IMMEDIATE 'DROP TABLE X'",
        "UNDROP TABLE ORDERS",
        "PRAGMA table_info(ORDERS)",
        "ATTACH DATABASE 'x.db' AS x",
        "WITH a AS (SELECT 1) DELETE FROM ORDERS",
    ],
)
def test_guardrail_blocks_everything_else(sql):
    assert not agent.is_read_only(sql)
    assert agent.run_read_only_sql.invoke({"query": sql}) == agent.READ_ONLY_ERROR


def test_empty_query():
    assert agent.run_read_only_sql.invoke({"query": "  "}) == "Error: Empty SQL query."


def test_model_choice(monkeypatch):
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    assert agent.get_default_model() == "openai/gpt-oss-120b"
    monkeypatch.delenv("GROQ_MODEL")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert agent.get_default_model() == "openai/gpt-oss-20b"
    ids = ["x", "llama-3", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert sorted(ids, key=agent._model_rank)[0] == "openai/gpt-oss-20b"


def test_key_file_wins_over_password(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "pw")
    monkeypatch.setenv("SNOWFLAKE_PRIVATE_KEY_FILE", "key.p8")
    settings = sc.connection_settings()
    assert settings["authenticator"] == "SNOWFLAKE_JWT" and "password" not in settings
    monkeypatch.delenv("SNOWFLAKE_PRIVATE_KEY_FILE")
    assert sc.connection_settings()["password"] == "pw"


def test_csv_load_and_offline_questions():
    conn, table, schema, count = agent.load_csv_to_sqlite(
        b"ID,ITEM\n1,Book\n2,Pen\n", "my-items.csv"
    )
    assert (table, count, schema[0]) == ("MY_ITEMS", 2, ("ID", "INT"))
    for question, word in (("describe columns", "ITEM"), ("how many rows", "**2**")):
        assert word in agent.run_csv_offline(conn, table, schema, question)[0]
    assert "Book" in agent.run_csv_offline(conn, table, schema, "show rows")[0]
    conn.close()


def test_csv_without_header():
    with pytest.raises(ValueError):
        agent.load_csv_to_sqlite(b"", "empty.csv")


def test_csv_with_blank_first_line():
    conn, _, schema, count = agent.load_csv_to_sqlite(b"\r\nID,ITEM\r\n1,Pen\r\n", "a.csv")
    assert (count, schema[0][0]) == (1, "ID")
    conn.close()
