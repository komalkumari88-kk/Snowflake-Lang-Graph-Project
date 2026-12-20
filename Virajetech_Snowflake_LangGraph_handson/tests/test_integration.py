"""Integration tests: the real LangGraph graph and the real screen, with a fake AI model."""

from pathlib import Path

import agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app" / "app.py")


class FakeModel:
    """First asks for a tool, then answers. It never calls the internet."""

    def __init__(self, sql):
        self.sql = sql

    def invoke(self, messages):
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(content="Done: " + messages[-1].content)
        call = {"name": "run_read_only_sql", "args": {"query": self.sql}, "id": "1"}
        return AIMessage(content="", tool_calls=[call])


def ask(sql):
    graph = agent.build_agent(llm=FakeModel(sql))
    return graph.invoke({"messages": [HumanMessage(content="q")]})["messages"][-1].content


def test_graph_runs_tool_and_answers(monkeypatch):
    db = agent.create_offline_db()

    class Conn:
        def cursor(self):
            return Cursor()

        def close(self):
            pass

    class Cursor:
        def execute(self, sql):
            self.cur = db.execute(sql)
            self.description = self.cur.description

        def fetchmany(self, n):
            return self.cur.fetchmany(n)

        def close(self):
            pass

    monkeypatch.setattr(agent, "get_connection", Conn)
    assert "208600" in ask("SELECT SUM(QUANTITY * PRICE) AS T FROM ORDER_DETAILS")


def test_graph_blocks_delete():
    assert agent.READ_ONLY_ERROR in ask("DELETE FROM ORDERS")


def test_screen_answers_in_mock_mode(monkeypatch):
    monkeypatch.setenv("APP_MODE", "mock")
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.chat_input[0].set_value("Show total revenue by city").run()
    assert not app.exception
    assert any("134,000" in m.value for m in app.markdown)


def test_auto_mode_falls_back_when_login_fails(monkeypatch):
    def fail():
        raise ConnectionError("no login")

    monkeypatch.setenv("APP_MODE", "auto")
    monkeypatch.setattr(agent, "get_connection", fail)
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.chat_input[0].set_value("how many orders").run()
    assert not app.exception
    assert any("**10** orders" in m.value for m in app.markdown)
