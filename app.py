"""The web app.  Run:  python app.py  then open http://127.0.0.1:8050"""

import json

import plotly.express as px
from dash import ALL, Dash, Input, Output, State, ctx, dash_table, dcc, html

from partnerlens import assistant, audit, build, config, llm, rules
from partnerlens.sql_agent import run_select

# First run: create the data, database and reports.
if not config.DB_PATH.exists() or not any(config.REPORT_DIR.glob("*.pdf")):
    build.main()

MODEL = llm.from_environment()
EXAMPLES = [
    "What is the loss ratio for Cyber in 2025?",
    "Which partner had the highest premium in 2025?",
    "What did Lattice report in Q2?",
    "Are any concentration limits breached?",
    "Should we renew Coral Bay Property?",
]


def table(columns, rows, page_size=12):
    return dash_table.DataTable(
        columns=[{"name": c, "id": c} for c in columns],
        data=[dict(zip(columns, r)) for r in rows], page_size=page_size,
        style_cell={"textAlign": "left", "padding": "6px 10px", "fontFamily": "inherit",
                    "fontSize": 13, "whiteSpace": "normal", "height": "auto"},
        style_header={"fontWeight": "bold", "background": "#eef2f7"},
        style_data_conditional=[{"if": {"filter_query": '{status} contains "ESCALATE"'},
                                 "background": "#fff1f0"}] if "status" in columns else [])


def card(label, value):
    return html.Div([html.B(value), html.Span(label)], className="card")


def overview():
    _, [[premium, ratio]] = run_select(
        "SELECT SUM(premium_usd), SUM(claims_usd)/SUM(premium_usd) FROM performance WHERE year=?",
        (config.LATEST_YEAR,))
    _, [[excluded]] = run_select(
        "SELECT COUNT(DISTINCT record_id) FROM quality_issues WHERE action='quarantine'")
    _, trend = run_select("SELECT quarter, line_of_business, SUM(claims_usd)/SUM(premium_usd) "
                          "FROM performance GROUP BY 1,2 ORDER BY 1")
    figure = px.line(x=[r[0] for r in trend], y=[r[2] for r in trend],
                     color=[r[1] for r in trend], markers=True,
                     labels={"x": "", "y": "Loss ratio", "color": ""})
    figure.update_layout(height=310, margin=dict(l=10, r=10, t=10, b=10), yaxis_tickformat=".0%",
                         plot_bgcolor="white")
    found = rules.concentration()
    return [
        html.Div([card(f"Premium {config.LATEST_YEAR} (USD)", f"{premium / 1e6:.1f}m"),
                  card(f"Loss ratio {config.LATEST_YEAR}", f"{ratio:.1%}"),
                  card("Limit breaches", str(len(rules.breaches()))),
                  card("Records held back by checks", str(excluded))], className="cards"),
        html.Div([html.Div(f"{b['type']} {b['name']}: {b['share']:.1%} (limit {b['limit']:.0%}). "
                           f"{config.ESCALATE}", className="alert") for b in rules.breaches()]),
        html.Div([html.H3("Loss ratio by line"), dcc.Graph(figure=figure)], className="panel"),
        html.Div([html.H3(f"Concentration, {config.LATEST_YEAR}"),
                  table(["type", "name", "share", "limit", "status"],
                        [[r["type"], r["name"], f"{r['share']:.1%}", f"{r['limit']:.0%}", r["status"]]
                         for r in found], 20)], className="panel"),
    ]


def quality_tab():
    columns, rows = run_select("SELECT record_id, partner_id, quarter, issue, action, detail "
                               "FROM quality_issues ORDER BY action, issue")
    return [html.Div([html.H3("Problems found before the data was used"),
                      html.P("Quarantined rows are left out of every figure. Warnings are fixed "
                             "and kept.", className="sub"), table(columns, rows, 20)],
                     className="panel")]


def ask_tab():
    return [html.Div([
        html.Div([dcc.Input(id="question", placeholder="Ask about partners, figures or reports",
                            debounce=False, n_submit=0, autoComplete="off"),
                  html.Button("Ask", id="go")], className="askrow"),
        html.Div([html.Button(e, id={"type": "example", "index": i}, className="chip")
                  for i, e in enumerate(EXAMPLES)]),
    ], className="panel"), html.Div(id="result")]


def audit_tab():
    entries = audit.read()
    columns = ["time", "question", "route", "engine", "status", "answer"]
    return [html.Div([html.H3("Every answer is logged"),
                      table(columns, [[str(e.get(c, "")) for c in columns] for e in entries], 10)
                      if entries else html.P("Nothing asked yet.")], className="panel")]


def evaluation_tab():
    path = config.ROOT / "eval" / "results.json"
    if not path.exists():
        return [html.P("Run: python -m partnerlens.evaluate")]
    report = (config.ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8")
    return [html.Div(dcc.Markdown(report.split("\n", 2)[2]), className="panel")]


TABS = {"overview": ("Overview", overview), "quality": ("Data quality", quality_tab),
        "ask": ("Ask", ask_tab), "audit": ("Audit log", audit_tab),
        "evaluation": ("Evaluation", evaluation_tab)}

app = Dash(__name__, title="PartnerLens", suppress_callback_exceptions=True)
app.layout = html.Div([
    html.H1("PartnerLens"),
    html.P("AI monitoring for underwriting partners. All data is synthetic. "
           + (f"Model: {MODEL.model_name}" if MODEL else "No model set up: running in rules mode."),
           className="sub"),
    dcc.Tabs(id="tab", value="overview",
             children=[dcc.Tab(label=label, value=key) for key, (label, _) in TABS.items()]),
    html.Div(id="content"),
], className="page")


@app.callback(Output("content", "children"), Input("tab", "value"))
def show_tab(name):
    return TABS[name][1]()


@app.callback(Output("result", "children"), Output("question", "value"),
              Input("go", "n_clicks"), Input("question", "n_submit"),
              Input({"type": "example", "index": ALL}, "n_clicks"),
              State("question", "value"), prevent_initial_call=True)
def run_question(_, __, clicks, typed):
    if isinstance(ctx.triggered_id, dict):
        if not any(clicks):
            return None, typed
        typed = EXAMPLES[ctx.triggered_id["index"]]
    if not typed or not typed.strip():
        return None, typed
    result = assistant.ask(typed, MODEL)
    parts = [html.P(f"How it was answered: {result['engine']}  |  status: {result['status']}",
                    className="sub"),
             html.Div(result["answer"], className="alert" if result["status"] == "escalate"
                      else "answer")]
    if result.get("sources"):
        parts.append(html.P("Source: " + "; ".join(result["sources"])))
    if result.get("rows"):
        parts.append(table(result["columns"], result["rows"], 8))
    if result.get("sql"):
        parts += [html.P("SQL that was run:", className="sub"), html.Pre(result["sql"])]
    return html.Div(parts, className="panel"), typed


if __name__ == "__main__":
    app.run(debug=False, port=8050)
