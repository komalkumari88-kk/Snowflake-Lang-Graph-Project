"""Streamlit chat UI for the Snowflake & CSV LangGraph agent."""

import csv
import html as html_lib
import io
import math
import os
import time

import streamlit as st
import streamlit.components.v1 as components
from agent import (
    build_agent,
    build_csv_agent,
    check_snowflake,
    get_kpi_summary,
    load_csv_to_sqlite,
    parse_table_output,
    run_csv_offline,
    run_offline_agent,
)
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

st.set_page_config(page_title="Snowflake LangGraph Agent", page_icon="❄️", layout="wide")
st.markdown(
    """
<style>
div[role="tablist"] {
    gap: 10px;
    background-color: #f1f5f9;
    padding: 8px;
    border-radius: 12px;
    border: 1px solid #cbd5e1;
}
button[role="tab"] {
    border-radius: 8px !important;
    padding: 10px 18px !important;
    font-weight: 600 !important;
    color: #334155 !important;
    background-color: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    transition: all 0.2s ease !important;
}
button[role="tab"]:hover {
    border-color: #2563eb !important;
    color: #1d4ed8 !important;
    background-color: #eff6ff !important;
}
button[role="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #2563eb, #1d4ed8) !important;
    color: #ffffff !important;
    border-color: #1d4ed8 !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35) !important;
}
button[role="tab"][aria-selected="true"] p {
    color: #ffffff !important;
}
div[data-baseweb="tab-highlight"] {
    display: none !important;
}
</style>
""",
    unsafe_allow_html=True,
)
st.title("❄️ Snowflake LangGraph Agent")
st.caption(
    "Ask natural-language questions about your Snowflake `ECOMMERCE_DB.SALES` or any uploaded CSV."
)


def render_workflow_diagram(
    container,
    active_node: str | None = None,
    completed_nodes: set[str] | None = None,
    tool_used: str | None = None,
) -> None:
    """Render a dark-mode LangGraph Studio style animated node canvas."""
    completed = completed_nodes or set()

    def node_cls(node_id: str) -> tuple[str, str]:
        if active_node == node_id:
            return ("running", "⚡ RUNNING")
        if node_id in completed:
            return ("done", "✓ DONE")
        return ("idle", "● IDLE")

    s_cls, s_badge = node_cls("START")
    c_cls, c_badge = node_cls("agent_core")
    if active_node in ("assistant_1", "assistant_2"):
        a_cls, a_badge = ("running", "⚡ RUNNING")
    elif "assistant_1" in completed:
        a_cls, a_badge = ("done", "✓ DONE")
    else:
        a_cls, a_badge = ("idle", "● IDLE")
    t_cls, t_badge = node_cls("tools")
    e_cls, e_badge = node_cls("END")
    tool_label = tool_used or "get_table_schema / run_read_only_sql"

    if active_node:
        banner = f"⚡ Live Execution: Running <b>{active_node.replace('_1', '').replace('_2', '')}</b>..."
        banner_cls = "banner-run"
    elif "END" in completed:
        banner = "✅ Execution Complete — Answer Ready"
        banner_cls = "banner-done"
    else:
        banner = "⏸ LangGraph Studio Canvas — Ready"
        banner_cls = "banner-idle"

    e1_active = (
        "edge-flow"
        if active_node in ("agent_core", "assistant_1")
        else ("edge-done" if "agent_core" in completed else "")
    )
    e2_active = (
        "edge-flow"
        if active_node == "assistant_1"
        else ("edge-done" if "assistant_1" in completed else "")
    )

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      body {{
        margin: 0;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        background: transparent;
      }}
      @keyframes pulseGlow {{
        0% {{ box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.5), 0 4px 14px rgba(37, 99, 235, 0.2); transform: translateY(0) scale(1); }}
        50% {{ box-shadow: 0 0 0 10px rgba(37, 99, 235, 0), 0 6px 22px rgba(37, 99, 235, 0.35); transform: translateY(-2px) scale(1.03); }}
        100% {{ box-shadow: 0 0 0 0 rgba(37, 99, 235, 0), 0 4px 14px rgba(37, 99, 235, 0.2); transform: translateY(0) scale(1); }}
      }}
      @keyframes dashMove {{
        from {{ stroke-dashoffset: 24; }}
        to {{ stroke-dashoffset: 0; }}
      }}
      .canvas {{
        background-color: #ffffff;
        background-image: radial-gradient(#e2e8f0 1.2px, transparent 1.2px);
        background-size: 18px 18px;
        border: 1px solid #cbd5e1;
        border-radius: 16px;
        padding: 16px 18px 20px 18px;
        color: #0f172a;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
      }}
      .banner {{
        display: inline-block;
        font-size: 12px;
        padding: 5px 14px;
        border-radius: 999px;
        margin-bottom: 14px;
        font-weight: 600;
      }}
      .banner-idle {{ background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }}
      .banner-run {{ background: #dbeafe; color: #1d4ed8; border: 1px solid #93c5fd; }}
      .banner-done {{ background: #dcfce7; color: #15803d; border: 1px solid #86efac; }}
      .row {{
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        flex-wrap: wrap;
      }}
      .node {{
        border-radius: 12px;
        padding: 11px 16px;
        min-width: 148px;
        text-align: center;
        border: 2px solid #cbd5e1;
        background: #ffffff;
        transition: all 0.25s ease;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
      }}
      .node.idle {{
        border-color: #cbd5e1;
        background: #ffffff;
      }}
      .node.running {{
        border-color: #2563eb;
        background: linear-gradient(145deg, #eff6ff, #ffffff);
        animation: pulseGlow 1.2s infinite;
      }}
      .node.done {{
        border-color: #16a34a;
        background: linear-gradient(145deg, #f0fdf4, #ffffff);
        box-shadow: 0 2px 12px rgba(22, 163, 74, 0.15);
      }}
      .pill {{
        display: inline-block;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.5px;
        padding: 2px 8px;
        border-radius: 999px;
        margin-bottom: 5px;
      }}
      .idle .pill {{ background: #f1f5f9; color: #64748b; }}
      .running .pill {{ background: #dbeafe; color: #1d4ed8; }}
      .done .pill {{ background: #dcfce7; color: #15803d; }}
      .title {{
        font-size: 14px;
        font-weight: 700;
        color: #0f172a;
      }}
      .sub {{
        font-size: 11px;
        color: #475569;
        margin-top: 2px;
      }}
      .edge-svg {{
        width: 44px;
        height: 24px;
      }}
      .edge-line {{
        stroke: #94a3b8;
        stroke-width: 2.2;
        fill: none;
      }}
      .edge-flow {{
        stroke: #2563eb;
        stroke-dasharray: 6 6;
        animation: dashMove 0.6s linear infinite;
      }}
      .edge-done {{
        stroke: #16a34a;
      }}
      .branch-labels {{
        display: flex;
        justify-content: center;
        gap: 90px;
        margin: 12px 0 6px 0;
        font-size: 11px;
        font-weight: 600;
        color: #475569;
      }}
      .bottom-row {{
        display: flex;
        justify-content: center;
        align-items: flex-start;
        gap: 44px;
        flex-wrap: wrap;
      }}
      .loop-note {{
        font-size: 11px;
        font-weight: 600;
        color: #2563eb;
        margin-top: 6px;
        text-align: center;
      }}
    </style>
    </head>
    <body>
      <div class="canvas">
        <div style="text-align:center;">
          <span class="banner {banner_cls}">{banner}</span>
        </div>

        <div class="row">
          <div class="node {s_cls}">
            <div class="pill">{s_badge}</div>
            <div class="title">🚀 START</div>
            <div class="sub">User Question</div>
          </div>

          <svg class="edge-svg" viewBox="0 0 44 24">
            <line x1="2" y1="12" x2="36" y2="12" class="edge-line {e1_active}" />
            <polygon points="35,7 43,12 35,17" fill="#64748b" />
          </svg>

          <div class="node {c_cls}">
            <div class="pill">{c_badge}</div>
            <div class="title">🧠 agent_core</div>
            <div class="sub">Context & Prompt</div>
          </div>

          <svg class="edge-svg" viewBox="0 0 44 24">
            <line x1="2" y1="12" x2="36" y2="12" class="edge-line {e2_active}" />
            <polygon points="35,7 43,12 35,17" fill="#64748b" />
          </svg>

          <div class="node {a_cls}">
            <div class="pill">{a_badge}</div>
            <div class="title">🤖 assistant</div>
            <div class="sub">LLM + Tool Bind</div>
          </div>
        </div>

        <div class="branch-labels">
          <div>↙ tool_calls?</div>
          <div>↘ no tool_calls</div>
        </div>

        <div class="bottom-row">
          <div>
            <div class="node {t_cls}" style="min-width:225px;">
              <div class="pill">{t_badge}</div>
              <div class="title">🛠️ tools</div>
              <div class="sub">{tool_label}</div>
            </div>
            <div class="loop-note">↺ returns SQL results back to assistant</div>
          </div>

          <div>
            <div class="node {e_cls}" style="min-width:175px;">
              <div class="pill">{e_badge}</div>
              <div class="title">🏁 END</div>
              <div class="sub">Final Answer</div>
            </div>
          </div>
        </div>
      </div>
    </body>
    </html>
    """
    with container:
        components.html(html, height=325)


def render_arch_diagram(
    container,
    active_node: str | None = None,
    completed_nodes: set[str] | None = None,
    mode_target: str = "Snowflake",
) -> None:
    """Render the System Architecture diagram with live running status."""
    completed = completed_nodes or set()

    def colors(node_id: str) -> tuple[str, str, str]:
        if active_node == node_id:
            return ("#1d4ed8", "#dbeafe", "🔵 Running")
        if node_id in completed:
            return ("#15803d", "#dcfce7", "✅ Done")
        return ("#64748b", "#f8fafc", "⚪ Idle")

    ui_c, ui_f, ui_s = colors("UI")
    ag_c, ag_f, ag_s = colors("Agent")
    tl_c, tl_f, tl_s = colors("Tools")
    sf_c, sf_f, sf_s = colors("Snowflake")
    sq_c, sq_f, sq_s = colors("SQLite")

    live_edge_color = (
        "#1d4ed8" if active_node == "Snowflake" or "Snowflake" in completed else "#94a3b8"
    )
    off_edge_color = "#1d4ed8" if active_node == "SQLite" or "SQLite" in completed else "#94a3b8"

    dot = f"""
    digraph Arch {{
        rankdir=LR;
        node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, penwidth=2];
        edge [fontname="Helvetica", fontsize=10, color="#64748b"];

        UI [label="Streamlit UI\\n(app.py)\\n({ui_s})", color="{ui_c}", fillcolor="{ui_f}"];
        Agent [label="LangGraph Agent\\n(agent.py)\\n({ag_s})", color="{ag_c}", fillcolor="{ag_f}"];
        Tools [label="SQL Guardrails & Tools\\n(Read-Only Check)\\n({tl_s})", color="{tl_c}", fillcolor="{tl_f}"];
        Snowflake [label="Snowflake Cloud DB\\n(ECOMMERCE_DB.SALES)\\n({sf_s})", color="{sf_c}", fillcolor="{sf_f}"];
        SQLite [label="Offline SQLite / CSV\\n(Local SQL Engine)\\n({sq_s})", color="{sq_c}", fillcolor="{sq_f}"];

        UI -> Agent [label=" User Query"];
        Agent -> Tools [label=" Tool Call"];
        Tools -> Snowflake [label=" Live Mode", color="{live_edge_color}"];
        Tools -> SQLite [label=" Offline / CSV", color="{off_edge_color}"];
        Agent -> UI [label=" Answer + SQL Trace"];
    }}
    """
    container.graphviz_chart(dot, use_container_width=True)


def render_backend_diagram(
    container,
    active_node: str | None = None,
    completed_nodes: set[str] | None = None,
) -> None:
    """Render the Backend Execution Workflow diagram with live running status."""
    completed = completed_nodes or set()

    def colors(node_id: str) -> tuple[str, str, str]:
        if active_node == node_id:
            return ("#1d4ed8", "#dbeafe", "🔵 Running")
        if node_id in completed:
            return ("#15803d", "#dcfce7", "✅ Done")
        return ("#64748b", "#f8fafc", "⚪ Idle")

    env_c, env_f, env_s = colors("Env")
    ag_c, ag_f, ag_s = colors("Agent")
    guard_c, guard_f, guard_s = colors("Guard")
    conn_c, conn_f, conn_s = colors("Conn")
    db_c, db_f, db_s = colors("DB")

    dot = f"""
    digraph Backend {{
        rankdir=LR;
        node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, penwidth=2];
        edge [fontname="Helvetica", fontsize=10, color="#64748b"];

        Env [label=".env / CSV Config\\nload_dotenv / CSV Loader\\n({env_s})", color="{env_c}", fillcolor="{env_f}"];
        Agent [label="agent.py\\nStateGraph / Offline Fallback\\n({ag_s})", color="{ag_c}", fillcolor="{ag_f}"];
        Guard [label="SQL Guardrail\\nRead-Only SELECT Check\\n({guard_s})", color="{guard_c}", fillcolor="{guard_f}"];
        Conn [label="snowflake_connection.py\\nget_connection() / SQLite3\\n({conn_s})", color="{conn_c}", fillcolor="{conn_f}"];
        DB [label="Snowflake / Local Table\\nExecute & Fetch (max 50)\\n({db_s})", color="{db_c}", fillcolor="{db_f}"];

        Env -> Agent [label=" Credentials / Schema"];
        Agent -> Guard [label=" Generated SQL"];
        Guard -> Conn [label=" Validated SELECT"];
        Conn -> DB [label=" Query"];
        DB -> Agent [label=" Formatted Rows"];
    }}
    """
    container.graphviz_chart(dot, use_container_width=True)


def _rows_to_csv_bytes(columns: list[str], rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _render_svg_pie_chart(chart_rows: list[dict]) -> None:
    """Render a crisp SVG donut/pie chart with legend and percentage labels."""
    total = sum(max(0.0, r["Value"]) for r in chart_rows)
    if total <= 0:
        st.info("Pie chart requires positive numeric values.")
        return

    palette = ["#2563eb", "#16a34a", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899"]
    cx, cy, radius = 100, 100, 82
    start_angle = -math.pi / 2
    slices_svg = []
    legend_html = []

    for i, item in enumerate(chart_rows):
        val = max(0.0, item["Value"])
        frac = val / total
        angle = frac * 2 * math.pi
        end_angle = start_angle + angle
        color = palette[i % len(palette)]

        if frac >= 0.9999:
            slices_svg.append(
                f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{color}">'
                f"<title>{html_lib.escape(item['Category'])}: {val:,.0f} (100%)</title></circle>"
            )
        elif val > 0:
            x1 = cx + radius * math.cos(start_angle)
            y1 = cy + radius * math.sin(start_angle)
            x2 = cx + radius * math.cos(end_angle)
            y2 = cy + radius * math.sin(end_angle)
            large_arc = 1 if angle > math.pi else 0
            path = (
                f"M {cx} {cy} L {x1:.2f} {y1:.2f} "
                f"A {radius} {radius} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
            )
            slices_svg.append(
                f'<path d="{path}" fill="{color}" stroke="#ffffff" stroke-width="2">'
                f"<title>{html_lib.escape(item['Category'])}: {val:,.0f} ({frac * 100:.1f}%)</title></path>"
            )

        legend_html.append(
            f'<div style="display:flex;align-items:center;gap:8px;font-size:12px;color:#0f172a;margin:4px 0;">'
            f'<span style="width:11px;height:11px;border-radius:3px;background:{color};display:inline-block;"></span>'
            f"<span><b>{html_lib.escape(item['Category'])}</b>: {val:,.0f} ({frac * 100:.1f}%)</span>"
            f"</div>"
        )
        start_angle = end_angle

    html = f"""
    <div style="display:flex;align-items:center;gap:22px;font-family:sans-serif;padding:8px 0;flex-wrap:wrap;">
      <svg width="200" height="200" viewBox="0 0 200 200">
        {"".join(slices_svg)}
        <circle cx="{cx}" cy="{cy}" r="38" fill="#ffffff" />
      </svg>
      <div>{"".join(legend_html)}</div>
    </div>
    """
    components.html(html, height=230)


def _render_result_extras(steps: list[str], msg_key: str) -> None:
    """Render auto-chart and CSV download button if a SQL step returned tabular data."""
    for idx, step in enumerate(steps):
        if not step.startswith("Result (run_read_only_sql):\n"):
            continue
        table_text = step.split("\n", 1)[1]
        parsed = parse_table_output(table_text)
        if not parsed:
            continue
        columns, rows = parsed

        if len(columns) >= 2 and len(rows) > 1:
            try:
                chart_rows = [
                    {"Category": str(r[0]), "Value": float(r[1].replace(",", ""))} for r in rows
                ]
                c_bar, c_pie = st.columns(2)
                with c_bar:
                    st.markdown("**Bar Chart**")
                    st.bar_chart({r["Category"]: r["Value"] for r in chart_rows})
                with c_pie:
                    st.markdown("**Pie Chart**")
                    _render_svg_pie_chart(chart_rows)
            except ValueError:
                pass

        st.download_button(
            label="⬇ Download Query Result (CSV)",
            data=_rows_to_csv_bytes(columns, rows),
            file_name="query_result.csv",
            mime="text/csv",
            key=f"dl_{msg_key}_{idx}",
        )
        break


with st.sidebar:
    st.header("Working Mode")
    mode = st.radio(
        "Execution Mode",
        options=[
            "Auto (Live + Offline Fallback)",
            "Live (Snowflake)",
            "Offline Demo",
        ],
        index=2 if os.getenv("APP_MODE") == "mock" else 0,
        help="Auto uses live Snowflake + LLM when online and switches to local SQLite demo data when offline.",
    )

    st.divider()
    st.subheader("Upload CSV (Works Like Snowflake)")
    uploaded_file = st.file_uploader(
        "Drop a CSV file to query it with SQL",
        type=["csv"],
        help="Loads your CSV into an in-memory SQL table so the LangGraph agent can query it just like Snowflake.",
    )

    csv_conn = None
    csv_table = None
    csv_schema: list[tuple[str, str]] = []
    csv_rows = 0
    if uploaded_file is not None:
        try:
            csv_conn, csv_table, csv_schema, csv_rows = load_csv_to_sqlite(
                uploaded_file.getvalue(),
                uploaded_file.name,
            )
            st.success(f"Active CSV: `{csv_table}` ({csv_rows} rows)")
        except Exception as exc:
            st.error(f"CSV load error: {exc}")

    st.divider()
    st.subheader("Try asking")
    sample_prompts = (
        [
            f"What columns exist in {csv_table}?",
            f"How many total rows are in {csv_table}?",
            f"Show the first 10 rows of {csv_table}.",
            f"Summarize numeric totals in {csv_table}.",
        ]
        if csv_table
        else [
            "What tables and columns exist in SALES?",
            "How many total orders are there?",
            "Show total revenue (quantity * price) by city.",
            "Which product has the highest total quantity ordered?",
        ]
    )
    selected_prompt = None
    for prompt in sample_prompts:
        if st.button(prompt, use_container_width=True):
            selected_prompt = prompt

    st.divider()
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.last_workflow = {"active": None, "completed": set(), "tool": None}
        st.session_state.last_arch = {"active": None, "completed": set(), "target": "Snowflake"}
        st.session_state.last_backend = {"active": None, "completed": set()}
        st.session_state.last_elapsed_ms = 0
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_workflow" not in st.session_state:
    st.session_state.last_workflow = {"active": None, "completed": set(), "tool": None}
if "last_arch" not in st.session_state:
    st.session_state.last_arch = {"active": None, "completed": set(), "target": "Snowflake"}
if "last_backend" not in st.session_state:
    st.session_state.last_backend = {"active": None, "completed": set()}
if "last_elapsed_ms" not in st.session_state:
    st.session_state.last_elapsed_ms = 0

tab_chat, tab_analytics, tab_workflow, tab_arch = st.tabs(
    [
        "💬 Chat",
        "📊 Analytics & Export",
        "🔄 Workflow & Running Processes",
        "🏗️ System Architecture",
    ]
)

with tab_workflow:
    st.subheader("LangGraph Agent Workflow & Running Processes")
    wf_box = st.empty()
    wf = st.session_state.last_workflow
    render_workflow_diagram(wf_box, wf["active"], wf["completed"], wf["tool"])

    if st.button("▶ Simulate Live Workflow Run", use_container_width=False):
        demo_completed = {"START"}
        render_workflow_diagram(wf_box, "agent_core", demo_completed)
        time.sleep(0.4)
        demo_completed.add("agent_core")
        render_workflow_diagram(wf_box, "assistant_1", demo_completed)
        time.sleep(0.5)
        demo_completed.add("assistant_1")
        render_workflow_diagram(wf_box, "tools", demo_completed, "run_read_only_sql")
        time.sleep(0.6)
        demo_completed.add("tools")
        render_workflow_diagram(wf_box, "assistant_2", demo_completed, "run_read_only_sql")
        time.sleep(0.5)
        demo_completed.update({"assistant_2", "END"})
        st.session_state.last_workflow = {
            "active": None,
            "completed": demo_completed,
            "tool": "run_read_only_sql",
        }
        render_workflow_diagram(wf_box, None, demo_completed, "run_read_only_sql")

    st.divider()
    st.subheader("Backend Execution Workflow")
    be_box = st.empty()
    be_state = st.session_state.last_backend
    render_backend_diagram(be_box, be_state["active"], be_state["completed"])

    if st.button("▶ Simulate Live Backend Run", use_container_width=False):
        be_done: set[str] = set()
        for step_node in ("Env", "Agent", "Guard", "Conn", "DB"):
            render_backend_diagram(be_box, step_node, be_done)
            time.sleep(0.4)
            be_done.add(step_node)
        st.session_state.last_backend = {"active": None, "completed": be_done}
        render_backend_diagram(be_box, None, be_done)

    st.markdown(
        """
### Running Processes
1. **Launcher (`run_app.bat`):** Activates `.venv` and starts the Streamlit server on `http://localhost:3333`.
2. **Input Capture (`app.py`):** Captures the user's question or uploaded CSV and passes history into LangGraph.
3. **Agent Core (`agent_core`):** Validates conversation state before reasoning.
4. **Reasoning (`assistant`):** Decides whether to call `get_table_schema` or `run_read_only_sql`.
5. **Execution (`tools`):** Validates read-only SQL and queries Snowflake or the local SQLite/CSV engine.
"""
    )

with tab_arch:
    st.subheader("System Architecture")
    arch_box = st.empty()
    arch_state = st.session_state.last_arch
    render_arch_diagram(
        arch_box,
        arch_state["active"],
        arch_state["completed"],
        arch_state["target"],
    )

    if st.button("▶ Simulate Live Architecture Run", use_container_width=False):
        target_db = "SQLite" if (mode == "Offline Demo" or csv_conn is not None) else "Snowflake"
        arch_done: set[str] = set()
        for step_node in ("UI", "Agent", "Tools", target_db):
            render_arch_diagram(arch_box, step_node, arch_done, target_db)
            time.sleep(0.45)
            arch_done.add(step_node)
        st.session_state.last_arch = {
            "active": None,
            "completed": arch_done,
            "target": target_db,
        }
        render_arch_diagram(arch_box, None, arch_done, target_db)


@st.cache_data(ttl=120, show_spinner=False)
def _cached_snowflake_kpi(mode: str) -> dict[str, str]:
    return get_kpi_summary(mode)


with tab_analytics:
    st.subheader("KPI Summary, Charts & CSV Export")
    if csv_conn is not None and csv_table:
        kpi = get_kpi_summary(mode, csv_conn=csv_conn, csv_table=csv_table, csv_rows=csv_rows)
    else:
        kpi = _cached_snowflake_kpi(mode)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Data Source", kpi["source"])
    k2.metric("Total Rows", kpi["rows"])
    k3.metric(kpi["metric_label"], kpi["metric_value"])
    k4.metric("Last Query Time", f"{st.session_state.last_elapsed_ms} ms")

    st.divider()
    latest_steps = []
    for msg in reversed(st.session_state.messages):
        if msg.get("steps"):
            latest_steps = msg["steps"]
            break

    if latest_steps:
        st.markdown("### Latest Query Visualization & Export")
        _render_result_extras(latest_steps, "analytics_latest")
        for step in latest_steps:
            if step.startswith("Result (run_read_only_sql):\n"):
                parsed = parse_table_output(step.split("\n", 1)[1])
                if parsed:
                    cols, rows = parsed
                    st.dataframe(
                        [dict(zip(cols, r, strict=False)) for r in rows],
                        use_container_width=True,
                    )
                    break
    else:
        st.markdown("### Revenue by City Overview (Bar & Pie Chart)")
        _, default_steps = run_offline_agent("Show total revenue (quantity * price) by city.")
        _render_result_extras(default_steps, "analytics_default")
        for step in default_steps:
            if step.startswith("Result (run_read_only_sql):\n"):
                parsed = parse_table_output(step.split("\n", 1)[1])
                if parsed:
                    cols, rows = parsed
                    st.dataframe(
                        [dict(zip(cols, r, strict=False)) for r in rows],
                        use_container_width=True,
                    )
                    break


with tab_chat:
    for idx, msg in enumerate(st.session_state.messages):  # noqa: B007
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("mode_badge"):
                st.caption(msg["mode_badge"])
            if msg.get("steps"):
                with st.expander("Tool calls & SQL", expanded=False):
                    for step in msg["steps"]:
                        st.code(step, language="text")

    user_input = (
        st.chat_input("Ask a question about your Snowflake or CSV data...") or selected_prompt
    )

    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        history = [
            HumanMessage(content=m["content"])
            if m["role"] == "user"
            else AIMessage(content=m["content"])
            for m in st.session_state.messages
        ]

        def update_live_wf(active: str | None, completed: set[str], tool_name: str | None = None):
            st.session_state.last_workflow = {
                "active": active,
                "completed": set(completed),
                "tool": tool_name,
            }

        def update_live_arch(active: str | None, completed: set[str], target: str = "Snowflake"):
            st.session_state.last_arch = {
                "active": active,
                "completed": set(completed),
                "target": target,
            }

        def update_live_backend(active: str | None, completed: set[str]):
            st.session_state.last_backend = {
                "active": active,
                "completed": set(completed),
            }

        with st.chat_message("assistant"):
            start_ts = time.perf_counter()
            final_answer = ""
            steps: list[str] = []
            mode_badge = ""
            completed: set[str] = {"START"}
            tool_used: str | None = None

            update_live_wf("agent_core", completed)
            target_label = (
                "SQLite" if (csv_conn is not None or mode == "Offline Demo") else "Snowflake"
            )
            update_live_arch("Agent", {"UI"}, target_label)
            update_live_backend("Agent", {"Env"})

            if csv_conn is not None and csv_table:
                if mode == "Offline Demo":
                    completed.update({"agent_core", "assistant_1", "tools", "assistant_2", "END"})
                    final_answer, steps = run_csv_offline(
                        csv_conn, csv_table, csv_schema, user_input
                    )
                    update_live_wf(None, completed, "CSV SQLite query")
                    update_live_arch(None, {"UI", "Agent", "Tools", "SQLite"}, "SQLite")
                    update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                    mode_badge = f"Mode: Uploaded CSV ({csv_table} • Offline)"
                else:
                    try:
                        csv_agent = build_csv_agent(csv_conn, csv_table, csv_schema)
                        assistant_pass = 0
                        for event in csv_agent.stream(
                            {"messages": history},
                            stream_mode="updates",
                            config={"recursion_limit": 12},
                        ):
                            for node_name, payload in event.items():
                                msgs = payload.get("messages", [])
                                if node_name == "agent_core":
                                    completed.add("agent_core")
                                    update_live_wf("assistant_1", completed)
                                elif node_name == "assistant":
                                    assistant_pass += 1
                                    for m in msgs:
                                        if isinstance(m, AIMessage) and m.tool_calls:
                                            tool_used = ", ".join(tc["name"] for tc in m.tool_calls)
                                            for tc in m.tool_calls:
                                                steps.append(
                                                    f"Tool: {tc['name']}\nArgs: {tc['args']}"
                                                )
                                            completed.add("assistant_1")
                                            update_live_wf("tools", completed, tool_used)
                                            update_live_arch("Tools", {"UI", "Agent"}, "SQLite")
                                            update_live_backend("Guard", {"Env", "Agent"})
                                        elif isinstance(m, AIMessage):
                                            final_answer = m.content
                                            completed.add(
                                                "assistant_1"
                                                if assistant_pass == 1
                                                else "assistant_2"
                                            )
                                elif node_name == "tools":
                                    for m in msgs:
                                        if isinstance(m, ToolMessage):
                                            steps.append(f"Result ({m.name}):\n{m.content}")
                                    completed.add("tools")
                                    update_live_wf("assistant_2", completed, tool_used)
                                    update_live_arch("SQLite", {"UI", "Agent", "Tools"}, "SQLite")
                                    update_live_backend("DB", {"Env", "Agent", "Guard", "Conn"})
                        completed.update({"assistant_2", "END"})
                        update_live_wf(None, completed, tool_used)
                        update_live_arch(None, {"UI", "Agent", "Tools", "SQLite"}, "SQLite")
                        update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                        mode_badge = f"Mode: Uploaded CSV ({csv_table} • LangGraph SQL)"
                    except Exception as exc:
                        if mode == "Auto (Live + Offline Fallback)":
                            final_answer, steps = run_csv_offline(
                                csv_conn, csv_table, csv_schema, user_input
                            )
                            completed.update(
                                {"agent_core", "assistant_1", "tools", "assistant_2", "END"}
                            )
                            update_live_wf(None, completed, "CSV offline fallback")
                            update_live_arch(None, {"UI", "Agent", "Tools", "SQLite"}, "SQLite")
                            update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                            mode_badge = (
                                f"Mode: Uploaded CSV Offline fallback ({type(exc).__name__})"
                            )
                        else:
                            st.error(f"Agent error: {exc}")
                            final_answer = ""
            elif mode == "Offline Demo":
                time.sleep(0.2)
                completed.add("agent_core")
                update_live_wf("assistant_1", completed)
                time.sleep(0.2)
                completed.add("assistant_1")
                update_live_wf("tools", completed, "SQLite offline query")
                update_live_arch("SQLite", {"UI", "Agent", "Tools"}, "SQLite")
                update_live_backend("DB", {"Env", "Agent", "Guard", "Conn"})
                time.sleep(0.25)
                final_answer, steps = run_offline_agent(user_input)
                completed.add("tools")
                update_live_wf("assistant_2", completed, "SQLite offline query")
                time.sleep(0.2)
                completed.update({"assistant_2", "END"})
                update_live_wf(None, completed, "SQLite offline query")
                update_live_arch(None, {"UI", "Agent", "Tools", "SQLite"}, "SQLite")
                update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                mode_badge = "Mode: Offline Demo (local SQLite mirror)"
            else:
                try:
                    check_snowflake()
                    agent = build_agent()
                    assistant_pass = 0
                    for event in agent.stream(
                        {"messages": history}, stream_mode="updates", config={"recursion_limit": 12}
                    ):
                        for node_name, payload in event.items():
                            msgs = payload.get("messages", [])
                            if node_name == "agent_core":
                                completed.add("agent_core")
                                update_live_wf("assistant_1", completed)
                            elif node_name == "assistant":
                                assistant_pass += 1
                                for m in msgs:
                                    if isinstance(m, AIMessage) and m.tool_calls:
                                        tool_used = ", ".join(tc["name"] for tc in m.tool_calls)
                                        for tc in m.tool_calls:
                                            steps.append(f"Tool: {tc['name']}\nArgs: {tc['args']}")
                                        completed.add("assistant_1")
                                        update_live_wf("tools", completed, tool_used)
                                        update_live_arch("Tools", {"UI", "Agent"}, "Snowflake")
                                        update_live_backend("Guard", {"Env", "Agent"})
                                    elif isinstance(m, AIMessage):
                                        final_answer = m.content
                                        completed.add(
                                            "assistant_1" if assistant_pass == 1 else "assistant_2"
                                        )
                            elif node_name == "tools":
                                for m in msgs:
                                    if isinstance(m, ToolMessage):
                                        steps.append(f"Result ({m.name}):\n{m.content}")
                                completed.add("tools")
                                update_live_wf("assistant_2", completed, tool_used)
                                update_live_arch("Snowflake", {"UI", "Agent", "Tools"}, "Snowflake")
                                update_live_backend("DB", {"Env", "Agent", "Guard", "Conn"})

                    completed.update({"assistant_2", "END"})
                    update_live_wf(None, completed, tool_used)
                    update_live_arch(None, {"UI", "Agent", "Tools", "Snowflake"}, "Snowflake")
                    update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                    mode_badge = "Mode: Live Snowflake"
                except Exception as exc:
                    if mode == "Auto (Live + Offline Fallback)":
                        completed.add("assistant_1")
                        update_live_wf("tools", completed, "SQLite offline fallback")
                        final_answer, steps = run_offline_agent(user_input)
                        completed.update({"tools", "assistant_2", "END"})
                        update_live_wf(None, completed, "SQLite offline fallback")
                        update_live_arch(None, {"UI", "Agent", "Tools", "SQLite"}, "SQLite")
                        update_live_backend(None, {"Env", "Agent", "Guard", "Conn", "DB"})
                        mode_badge = (
                            f"Mode: Offline Demo fallback (Live unavailable: {type(exc).__name__})"
                        )
                    else:
                        update_live_wf(None, set())
                        update_live_arch(None, set())
                        update_live_backend(None, set())
                        st.error(f"Agent error: {exc}")
                        final_answer = ""

            elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
            st.session_state.last_elapsed_ms = elapsed_ms

            if final_answer:
                st.markdown(final_answer)
                if mode_badge:
                    st.caption(f"{mode_badge} • {elapsed_ms} ms")
                if steps:
                    with st.expander("Tool calls & SQL", expanded=False):
                        for step in steps:
                            st.code(step, language="text")

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": final_answer,
                        "steps": steps,
                        "mode_badge": f"{mode_badge} • {elapsed_ms} ms",
                    }
                )
