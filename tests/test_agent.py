"""Unit tests for the Snowflake & CSV LangGraph agent."""

import unittest

from agent import (
    _format_rows,
    _model_rank,
    load_csv_to_sqlite,
    parse_table_output,
    run_csv_offline,
    run_offline_agent,
    run_read_only_sql,
)


class TestFormattingAndParsing(unittest.TestCase):
    """Tests for table formatting and parsing helpers."""

    def test_format_rows_with_data(self):
        result = _format_rows(["ID", "NAME"], [(1, "Alice"), (2, "Bob")])
        lines = result.splitlines()
        self.assertEqual(lines[0], "ID | NAME")
        self.assertEqual(lines[1], "---+-----")
        self.assertEqual(lines[2], "1 | Alice")
        self.assertEqual(lines[3], "2 | Bob")

    def test_format_rows_empty(self):
        result = _format_rows(["ID", "NAME"], [])
        self.assertEqual(result, "ID | NAME\n(0 rows)")

    def test_parse_table_output_valid(self):
        raw = "CITY | TOTAL_REVENUE\n---- + -------------\nBangalore | 61000\nDelhi | 60000"
        parsed = parse_table_output(raw)
        self.assertIsNotNone(parsed)
        cols, rows = parsed
        self.assertEqual(cols, ["CITY", "TOTAL_REVENUE"])
        self.assertEqual(rows, [["Bangalore", "61000"], ["Delhi", "60000"]])

    def test_parse_table_output_invalid(self):
        self.assertIsNone(parse_table_output("Just a plain sentence."))
        self.assertIsNone(parse_table_output("A | B\nnot a separator\n1 | 2"))


class TestCsvPipeline(unittest.TestCase):
    """Tests for CSV-to-SQLite loading and offline CSV queries."""

    def test_load_csv_to_sqlite_types_and_rows(self):
        csv_data = b"Order Id,Product Name,Quantity,Price\n1,Laptop,2,55000.5\n2,Mouse,,499.0\n"
        conn, table_name, schema, row_count = load_csv_to_sqlite(csv_data, "my-orders.csv")
        try:
            self.assertEqual(table_name, "MY_ORDERS")
            self.assertEqual(row_count, 2)
            self.assertEqual(
                schema,
                [
                    ("ORDER_ID", "INT"),
                    ("PRODUCT_NAME", "TEXT"),
                    ("QUANTITY", "INT"),
                    ("PRICE", "REAL"),
                ],
            )
            rows = conn.execute('SELECT * FROM "MY_ORDERS" ORDER BY ORDER_ID').fetchall()
            self.assertEqual(rows[0], (1, "Laptop", 2, 55000.5))
            self.assertEqual(rows[1], (2, "Mouse", None, 499.0))
        finally:
            conn.close()

    def test_load_csv_to_sqlite_empty_raises(self):
        with self.assertRaises(ValueError):
            load_csv_to_sqlite(b"", "empty.csv")

    def test_run_csv_offline_schema_and_count(self):
        csv_data = b"ID,ITEM\n1,Book\n2,Pen\n3,Bag\n"
        conn, table_name, schema, _ = load_csv_to_sqlite(csv_data, "items.csv")
        try:
            schema_ans, schema_steps = run_csv_offline(conn, table_name, schema, "Describe columns")
            self.assertIn("ITEMS", schema_ans)
            self.assertIn("ITEM", schema_ans)
            self.assertTrue(any("get_table_schema" in s for s in schema_steps))

            count_ans, count_steps = run_csv_offline(conn, table_name, schema, "How many rows?")
            self.assertIn("**3**", count_ans)
            self.assertTrue(any("COUNT(*)" in s for s in count_steps))
        finally:
            conn.close()


class TestOfflineAgentAndSqlGuardrails(unittest.TestCase):
    """Tests for offline Snowflake fallback and SQL read-only guardrails."""

    def test_run_offline_agent_schema(self):
        answer, steps = run_offline_agent("What columns are in the table?")
        self.assertIn("ORDERS", answer)
        self.assertIn("ORDER_ID", answer)
        self.assertTrue(any("get_table_schema" in s for s in steps))

    def test_run_offline_agent_city_revenue(self):
        answer, steps = run_offline_agent("Show total revenue by city")
        self.assertIn("Bangalore", answer)
        self.assertIn("Delhi", answer)
        self.assertTrue(any("SUM(QUANTITY * PRICE)" in s for s in steps))

    def test_run_read_only_sql_blocks_empty_and_mutations(self):
        self.assertEqual(run_read_only_sql.invoke({"query": "   "}), "Error: Empty SQL query.")
        for stmt in (
            "DELETE FROM ORDERS",
            "DROP TABLE ORDERS",
            "INSERT INTO ORDERS VALUES (1, 'a', 'b', 'c', 1, 10)",
            "UPDATE ORDERS SET PRICE = 0",
        ):
            result = run_read_only_sql.invoke({"query": stmt})
            self.assertEqual(result, "Error: Only read-only SELECT queries are allowed.")

    def test_model_rank_ordering(self):
        models = ["other-model", "llama-3.3-70b", "qwen-2.5", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
        models.sort(key=_model_rank)
        self.assertEqual(
            models,
            ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen-2.5", "llama-3.3-70b", "other-model"],
        )


if __name__ == "__main__":
    unittest.main()
