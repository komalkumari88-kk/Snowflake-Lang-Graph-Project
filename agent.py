"""LangGraph agent for Snowflake and uploaded CSV data."""

import csv
import io
import os
import re
import sqlite3
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from groq import Groq
from langchain_core.messages import AnyMessage, SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from snowflake_connection import get_connection

load_dotenv(override=True)

SYSTEM_PROMPT = """You are a helpful Snowflake Data Analyst agent.
You have access to a Snowflake database (`ECOMMERCE_DB`, schema `SALES`).
Always inspect the schema with `get_table_schema` if you are unsure of table or column names.
Use `run_read_only_sql` to query data and answer the user's question accurately.
Only write valid Snowflake SELECT queries. Never invent numbers—always query Snowflake first."""

_MUTATING_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|MERGE|GRANT|REVOKE|COPY|PUT|REMOVE)\b",
    re.IGNORECASE,
)

_EXCLUDED_MODEL_PARTS = (
    "whisper",
    "tts",
    "guard",
    "safeguard",
    "prompt-guard",
    "compound",
    "allam",
    "orpheus",
)


class AgentState(TypedDict):
    """Conversation state for the LangGraph agent."""

    messages: Annotated[list[AnyMessage], add_messages]


def _format_rows(columns: list[str], rows: list[tuple]) -> str:
    header = " | ".join(columns)
    separator = "-+-".join("-" * len(c) for c in columns)
    body = [" | ".join(str(v) for v in row) for row in rows]
    return "\n".join([header, separator, *body]) if body else f"{header}\n(0 rows)"


def parse_table_output(text: str) -> tuple[list[str], list[list[str]]] | None:
    """Parse formatted pipe-delimited SQL tool output into (columns, rows)."""
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) < 3:
        return None
    sep = lines[1].strip()
    if not sep or not set(sep) <= {"-", "+", " "}:
        return None
    columns = [c.strip() for c in lines[0].split("|")]
    rows = [[cell.strip() for cell in line.split("|")] for line in lines[2:]]
    if not columns or not rows:
        return None
    return columns, rows


@tool
def get_table_schema() -> str:
    """Return tables and columns in ECOMMERCE_DB.SALES from Snowflake."""
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
            FROM ECOMMERCE_DB.INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = 'SALES'
            ORDER BY TABLE_NAME, ORDINAL_POSITION
            """
        )
        rows = cur.fetchall()
        cur.close()
        if not rows:
            return "No tables found in ECOMMERCE_DB.SALES."
        lines = [f"{table}.{col} ({dtype})" for table, col, dtype in rows]
        return "\n".join(lines)
    except Exception as exc:
        return f"Error fetching schema: {exc}"
    finally:
        if conn:
            conn.close()


@tool
def run_read_only_sql(query: str) -> str:
    """Execute a read-only SQL SELECT query on Snowflake and return up to 50 rows."""
    cleaned = query.strip().rstrip(";")
    if not cleaned:
        return "Error: Empty SQL query."
    if _MUTATING_SQL.search(cleaned):
        return "Error: Only read-only SELECT queries are allowed."

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(cleaned)
        columns = [col[0] for col in cur.description] if cur.description else []
        rows = cur.fetchmany(50)
        cur.close()
        if not columns:
            return "Query executed successfully (no rows returned)."
        return _format_rows(columns, rows)
    except Exception as exc:
        return f"SQL Error: {exc}"
    finally:
        if conn:
            conn.close()


TOOLS = [get_table_schema, run_read_only_sql]


def _model_rank(model_id: str) -> tuple[int, str]:
    lower = model_id.lower()
    if "gpt-oss-20b" in lower:
        return (0, model_id)
    if "gpt-oss-120b" in lower:
        return (1, model_id)
    if "qwen" in lower:
        return (2, model_id)
    if "llama-3.3" in lower or "llama-4" in lower:
        return (3, model_id)
    if "llama" in lower:
        return (4, model_id)
    return (5, model_id)


def get_default_model() -> str:
    """Select the best available tool-calling model automatically."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "openai/gpt-oss-20b"
    try:
        client = Groq(api_key=api_key)
        models = [
            m.id
            for m in client.models.list().data
            if not any(part in m.id.lower() for part in _EXCLUDED_MODEL_PARTS)
        ]
        models.sort(key=_model_rank)
        return models[0] if models else "openai/gpt-oss-20b"
    except Exception:
        return "openai/gpt-oss-20b"


def _compile_graph(tools: list, system_prompt: str, model_name: str | None = None):
    """Compile a LangGraph StateGraph with agent_core -> assistant -> tools loop."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set in .env")

    selected_model = model_name or get_default_model()
    llm = ChatGroq(model=selected_model, api_key=api_key, temperature=0).bind_tools(tools)

    def agent_core_node(state: AgentState) -> dict:
        """Agent Core: validate conversation state before LLM reasoning."""
        return {}

    def assistant_node(state: AgentState) -> dict:
        messages = [SystemMessage(content=system_prompt), *state["messages"]]
        response = llm.invoke(messages)
        return {"messages": [response]}

    graph = StateGraph(AgentState)
    graph.add_node("agent_core", agent_core_node)
    graph.add_node("assistant", assistant_node)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "agent_core")
    graph.add_edge("agent_core", "assistant")
    graph.add_conditional_edges("assistant", tools_condition)
    graph.add_edge("tools", "assistant")

    return graph.compile()


def build_agent(model_name: str | None = None):
    """Build and compile the Snowflake LangGraph agent."""
    return _compile_graph(TOOLS, SYSTEM_PROMPT, model_name=model_name)


def _infer_sqlite_type(values: list[str]) -> str:
    non_empty = [v.strip() for v in values if v and v.strip()]
    if not non_empty:
        return "TEXT"
    try:
        for v in non_empty:
            int(v)
        return "INT"
    except ValueError:
        pass
    try:
        for v in non_empty:
            float(v)
        return "REAL"
    except ValueError:
        return "TEXT"


def _cast_value(value: str, col_type: str):
    cleaned = value.strip() if value is not None else ""
    if cleaned == "":
        return None
    if col_type == "INT":
        return int(cleaned)
    if col_type == "REAL":
        return float(cleaned)
    return cleaned


def load_csv_to_sqlite(csv_bytes: bytes, filename: str) -> tuple[sqlite3.Connection, str, list[tuple[str, str]], int]:
    """Load an uploaded CSV into an in-memory SQLite table so it can be queried via SQL."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    raw_rows = [row for row in reader if any(v and v.strip() for v in row.values())]
    if not reader.fieldnames:
        raise ValueError("Uploaded CSV has no header row.")

    safe_name = re.sub(r"[^A-Za-z0-9_]", "_", os.path.splitext(filename)[0]).upper() or "UPLOADED_CSV"
    columns = [re.sub(r"[^A-Za-z0-9_]", "_", c.strip()).upper() for c in reader.fieldnames]
    col_types = [
        _infer_sqlite_type([r.get(orig, "") for r in raw_rows])
        for orig in reader.fieldnames
    ]
    schema = list(zip(columns, col_types))

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    col_defs = ", ".join(f'"{col}" {dtype}' for col, dtype in schema)
    conn.execute(f'CREATE TABLE "{safe_name}" ({col_defs})')

    placeholders = ", ".join("?" for _ in schema)
    insert_sql = f'INSERT INTO "{safe_name}" VALUES ({placeholders})'
    typed_rows = [
        tuple(_cast_value(r.get(orig, ""), dtype) for orig, (_, dtype) in zip(reader.fieldnames, schema))
        for r in raw_rows
    ]
    conn.executemany(insert_sql, typed_rows)
    conn.commit()
    return conn, safe_name, schema, len(typed_rows)


def build_csv_agent(conn: sqlite3.Connection, table_name: str, schema: list[tuple[str, str]], model_name: str | None = None):
    """Build a LangGraph agent that queries an uploaded CSV via SQLite just like Snowflake."""
    schema_lines = "\n".join(f"{table_name}.{col} ({dtype})" for col, dtype in schema)

    @tool
    def get_table_schema() -> str:
        """Return the table and columns for the uploaded CSV dataset."""
        return schema_lines

    @tool
    def run_read_only_sql(query: str) -> str:
        """Execute a read-only SQLite SELECT query on the uploaded CSV table and return up to 50 rows."""
        cleaned = query.strip().rstrip(";")
        if not cleaned:
            return "Error: Empty SQL query."
        if _MUTATING_SQL.search(cleaned):
            return "Error: Only read-only SELECT queries are allowed."
        try:
            cur = conn.execute(cleaned)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchmany(50)
            if not cols:
                return "Query executed successfully (no rows returned)."
            return _format_rows(cols, rows)
        except Exception as exc:
            return f"SQL Error: {exc}"

    csv_prompt = (
        f"You are a helpful Data Analyst agent.\n"
        f"You have access to the uploaded CSV loaded as SQLite table `{table_name}`.\n"
        f"Always inspect the schema with `get_table_schema` if unsure of column names.\n"
        f"Use `run_read_only_sql` with valid SQLite SELECT syntax to answer accurately."
    )
    return _compile_graph([get_table_schema, run_read_only_sql], csv_prompt, model_name=model_name)


def run_csv_offline(conn: sqlite3.Connection, table_name: str, schema: list[tuple[str, str]], question: str) -> tuple[str, list[str]]:
    """Offline fallback for an uploaded CSV when Groq LLM is unavailable."""
    q = question.lower()
    steps: list[str] = []
    if any(w in q for w in ("table", "column", "schema", "describe")):
        schema_text = "\n".join(f"{table_name}.{c} ({t})" for c, t in schema)
        steps.append("Tool: get_table_schema\nArgs: {}")
        steps.append(f"Result (get_table_schema):\n{schema_text}")
        cols_md = "\n".join(f"- `{c}` ({t})" for c, t in schema)
        return f"Uploaded table **`{table_name}`** has columns:\n{cols_md}", steps

    if any(w in q for w in ("how many", "count")):
        sql = f'SELECT COUNT(*) AS TOTAL_ROWS FROM "{table_name}";'
        cur = conn.execute(sql)
        rows = cur.fetchall()
        table_str = _format_rows(["TOTAL_ROWS"], rows)
        steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
        steps.append(f"Result (run_read_only_sql):\n{table_str}")
        return f"There are **{rows[0][0]}** rows in `{table_name}`.", steps

    sql = f'SELECT * FROM "{table_name}" LIMIT 50;'
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    table_str = _format_rows(cols, rows)
    steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
    steps.append(f"Result (run_read_only_sql):\n{table_str}")
    return f"Here are rows from `{table_name}`:\n\n```text\n{table_str}\n```", steps


def _create_offline_db() -> sqlite3.Connection:
    """Create an in-memory SQLite mirror of ECOMMERCE_DB.SALES.ORDERS for offline demos."""
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE ORDERS (
            ORDER_ID INT,
            CUSTOMER_NAME TEXT,
            PRODUCT_NAME TEXT,
            CITY TEXT,
            QUANTITY INT,
            PRICE REAL
        )
        """
    )
    conn.executemany(
        "INSERT INTO ORDERS VALUES (?, ?, ?, ?, ?, ?)",
        [
            (1, "komal", "Laptop", "Bangalore", 1, 55000),
            (2, "Priya", "Mobile", "Delhi", 2, 20000),
            (3, "Amit", "Laptop", "Pune", 1, 55000),
            (4, "Neha", "Headphones", "Bangalore", 3, 2000),
            (5, "Ravi", "Mobile", "Delhi", 1, 20000),
        ],
    )
    conn.commit()
    return conn


def run_offline_agent(question: str) -> tuple[str, list[str]]:
    """Run a local SQLite-backed fallback so the app works even when offline."""
    q = question.lower()
    conn = _create_offline_db()
    steps: list[str] = []

    try:
        if any(word in q for word in ("table", "column", "schema", "describe")):
            schema_text = "\n".join(
                [
                    "ORDERS.ORDER_ID (NUMBER)",
                    "ORDERS.CUSTOMER_NAME (TEXT)",
                    "ORDERS.PRODUCT_NAME (TEXT)",
                    "ORDERS.CITY (TEXT)",
                    "ORDERS.QUANTITY (NUMBER)",
                    "ORDERS.PRICE (FLOAT)",
                ]
            )
            steps.append("Tool: get_table_schema\nArgs: {}")
            steps.append(f"Result (get_table_schema):\n{schema_text}")
            answer = (
                "In `ECOMMERCE_DB.SALES`, there is one table **`ORDERS`** with these columns:\n"
                "- `ORDER_ID` (NUMBER)\n"
                "- `CUSTOMER_NAME` (TEXT)\n"
                "- `PRODUCT_NAME` (TEXT)\n"
                "- `CITY` (TEXT)\n"
                "- `QUANTITY` (NUMBER)\n"
                "- `PRICE` (FLOAT)"
            )
            return answer, steps

        if "city" in q and ("revenue" in q or "total" in q or "sales" in q):
            sql = (
                "SELECT CITY, SUM(QUANTITY * PRICE) AS TOTAL_REVENUE "
                "FROM ORDERS GROUP BY CITY ORDER BY TOTAL_REVENUE DESC;"
            )
            cur = conn.execute(sql)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            table_str = _format_rows(cols, rows)
            steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
            steps.append(f"Result (run_read_only_sql):\n{table_str}")
            lines = "\n".join(f"- **{city}**: {rev:,.0f}" for city, rev in rows)
            return f"Total revenue by city:\n{lines}", steps

        if "highest" in q or "top" in q or "most" in q:
            sql = (
                "SELECT PRODUCT_NAME, SUM(QUANTITY) AS TOTAL_QUANTITY "
                "FROM ORDERS GROUP BY PRODUCT_NAME ORDER BY TOTAL_QUANTITY DESC LIMIT 1;"
            )
            cur = conn.execute(sql)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            table_str = _format_rows(cols, rows)
            steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
            steps.append(f"Result (run_read_only_sql):\n{table_str}")
            product, qty = rows[0]
            return f"The product with the highest total quantity ordered is **{product}** ({qty} units).", steps

        if "how many" in q or "count" in q:
            sql = "SELECT COUNT(*) AS TOTAL_ORDERS FROM ORDERS;"
            cur = conn.execute(sql)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            table_str = _format_rows(cols, rows)
            steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
            steps.append(f"Result (run_read_only_sql):\n{table_str}")
            return f"There are **{rows[0][0]}** total orders in `ECOMMERCE_DB.SALES.ORDERS`.", steps

        if "revenue" in q or "total" in q:
            sql = "SELECT SUM(QUANTITY * PRICE) AS TOTAL_REVENUE FROM ORDERS;"
            cur = conn.execute(sql)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            table_str = _format_rows(cols, rows)
            steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
            steps.append(f"Result (run_read_only_sql):\n{table_str}")
            return f"Total revenue across all orders is **{rows[0][0]:,.0f}**.", steps

        sql = "SELECT * FROM ORDERS LIMIT 50;"
        cur = conn.execute(sql)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        table_str = _format_rows(cols, rows)
        steps.append(f"Tool: run_read_only_sql\nArgs: {{'query': '{sql}'}}")
        steps.append(f"Result (run_read_only_sql):\n{table_str}")
        return f"Here are the current rows in `ORDERS`:\n\n```text\n{table_str}\n```", steps
    finally:
        conn.close()


def get_kpi_summary(
    mode: str,
    csv_conn: sqlite3.Connection | None = None,
    csv_table: str | None = None,
    csv_rows: int = 0,
) -> dict[str, str]:
    """Return top-level KPI metrics for Snowflake, Offline Demo, or Uploaded CSV."""
    if csv_conn is not None and csv_table:
        return {
            "source": f"CSV ({csv_table})",
            "rows": str(csv_rows),
            "metric_label": "Status",
            "metric_value": "Ready for SQL",
        }
    if mode == "Offline Demo":
        return {
            "source": "Offline SQLite",
            "rows": "5",
            "metric_label": "Total Revenue",
            "metric_value": "171,000",
        }
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*), SUM(QUANTITY * PRICE) FROM ECOMMERCE_DB.SALES.ORDERS")
        count, rev = cur.fetchone()
        cur.close()
        conn.close()
        return {
            "source": "Live Snowflake",
            "rows": str(count),
            "metric_label": "Total Revenue",
            "metric_value": f"{rev:,.0f}" if rev is not None else "0",
        }
    except Exception:
        return {
            "source": "Offline Fallback",
            "rows": "5",
            "metric_label": "Total Revenue",
            "metric_value": "171,000",
        }
