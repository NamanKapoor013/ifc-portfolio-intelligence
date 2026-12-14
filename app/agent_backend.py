"""IFC Portfolio Intelligence: Databricks Apps backend.

Adapted from 03_build_agent.py. Provides Genie, governed UC function tools,
restricted external research, and the custom GPT-OSS tool-calling loop.
No Streamlit UI code is included.

Every figure and ranking comes from governed Unity Catalog functions in
workspace.ifc_agent, the same functions the dashboard uses.
"""

import csv
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import mlflow
import pandas as pd
from databricks import sql
from databricks.sdk.core import Config
from databricks_ai_bridge.genie import Genie
from databricks_langchain import ChatDatabricks
from ddgs import DDGS
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

BACKEND_VERSION = "2026-11-16-governed-functions"
MAX_STEPS = 15
INDUSTRIES = ["Agribusiness", "Manufacturing", "Energy", "Finance", "Telecom"]
TOPICS = ["investment outlook", "credit risk", "regulation and policy", "growth and demand"]
SEARCH_TERMS = {
    "Agribusiness": "agribusiness food agriculture emerging markets",
    "Manufacturing": "manufacturing industrial sector emerging markets",
    "Energy": "energy power renewables emerging markets",
    "Finance": "banks financial sector emerging markets",
    "Telecom": "telecom digital infrastructure emerging markets",
}
TRUSTED = ["Reuters", "Bloomberg", "Financial Times", "CNBC", "The Economist",
           "Wall Street Journal", "World Bank", "IMF", "IEA", "S&P Global",
           "Moody's", "Fitch", "McKinsey", "Nikkei", "BBC"]
RESEARCH_TOOLS = {"search_industry_research", "search_all_industries_research"}

# MLflow tracing can be enabled later by attaching an MLflow experiment app resource.
if os.getenv("MLFLOW_EXPERIMENT_ID"):
    mlflow.set_tracking_uri("databricks")
    mlflow.set_experiment(experiment_id=os.environ["MLFLOW_EXPERIMENT_ID"])
RANKING_TOOLS = {"rank_clients_for_review", "rank_clients_to_back"}


def _enabled(name, default="false"):
    return os.getenv(name, default).strip().lower() == "true"


@lru_cache(maxsize=1)
def _cfg():
    # Databricks Apps injects app service-principal credentials automatically.
    return Config()


def _connection():
    warehouse_id = os.environ["SQL_WAREHOUSE_ID"]
    cfg = _cfg()
    return sql.connect(
        server_hostname=cfg.host.removeprefix("https://").removeprefix("http://"),
        http_path=f"/sql/1.0/warehouses/{warehouse_id}",
        credentials_provider=lambda: cfg.authenticate,
    )


def _sql_dataframe(query, **params):
    with _connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, parameters=params or None)
            columns = [item[0] for item in cursor.description]
            records = [tuple(row) for row in cursor.fetchall()]
    return pd.DataFrame(records, columns=columns)


def _governed_query(query, **params):
    df = _sql_dataframe(query, **params)
    # The original query and column labels are kept for traceability.
    return f"SOURCE: SQL Warehouse | SQL: {query} | Parameters: {params}\n\n{df.to_csv(index=False)}"


@lru_cache(maxsize=1)
def _genie():
    return Genie(space_id=os.environ["GENIE_SPACE_ID"])


@tool
def ask_portfolio_genie(question: str) -> str:
    """Ask Genie an ad hoc IFC portfolio question about investments, region, country,
    product, status, or timeline. Returns SQL and results, where available."""
    response = _genie().ask_question(question)
    result_text = str(response.result)
    # Genie sometimes returns permission/query errors as a result string rather
    # than raising an exception. Do not present those as successful analysis.
    if any(marker in result_text.lower() for marker in
           ("permission_denied", "genie query failed with error", "failed to fetch tables")):
        return "UNAVAILABLE: Genie could not retrieve the portfolio data. " + result_text
    return (f"SOURCE: IFC Portfolio Analytics Genie | SQL: {response.query or 'Not returned'}"
            f"\n\n{result_text}")


@tool
def get_client_profile(client: str) -> str:
    """Fetch governed exposure, risk and performance evidence for a client ID or name."""
    return _governed_query("SELECT * FROM workspace.ifc_agent.get_client_profile(:c)", c=client)


@tool
def get_client_projects(client: str) -> str:
    """Fetch supporting project-level evidence for an IFC client ID or name."""
    return _governed_query("SELECT * FROM workspace.ifc_agent.get_client_projects(:c)", c=client)


@tool
def get_industry_summary() -> str:
    """Fetch validated Active-project exposure, risk and performance by industry."""
    return _governed_query(
        "SELECT * FROM workspace.ifc_agent.get_industry_summary() "
        "ORDER BY ecl_pct_of_active_disbursed DESC"
    )


@tool
def rank_clients_for_review(top_n: int = 5) -> str:
    """Clients to reduce or place under review, ranked by Active Past Due exposure,
    then Watchlist exposure, then risk rating. Governed ranking; take clients in this order."""
    return _governed_query(
        "SELECT * FROM workspace.ifc_agent.rank_clients_for_review(:n)", n=int(top_n)
    )


@tool
def rank_clients_to_back(top_n: int = 5) -> str:
    """Clients to continue investing in: 5+ Active projects, none Past Due or on the Watchlist,
    lowest maximum risk rating, then largest active exposure. Governed ranking; take in this order."""
    return _governed_query(
        "SELECT * FROM workspace.ifc_agent.rank_clients_to_back(:n)", n=int(top_n)
    )


@tool
def get_portfolio_kpis() -> str:
    """The four headline CFO Office KPIs shown on the dashboard: Board-approved investment,
    disbursed capital, undisbursed capital (proxy) and capital requiring attention, with the
    population and method of each. Use for any portfolio-wide total of these measures."""
    return _governed_query(
        "SELECT * FROM workspace.ifc_agent.get_portfolio_kpis() ORDER BY display_order"
    )


def _log_research(df, industry, topic, query):
    # Table must exist and app must have MODIFY permission; don't silently skip auditing.
    statement = """INSERT INTO workspace.ifc_agent.research_log
        (published, source, title, url, summary, source_tier,
         retrieved_at, industry, topic, query)
        VALUES (:published, :source, :title, :url, :summary, :source_tier,
                :retrieved_at, :industry, :topic, :query)"""
    stamp = datetime.now(timezone.utc).isoformat()
    with _connection() as connection:
        with connection.cursor() as cursor:
            for row in df.to_dict(orient="records"):
                row.update(retrieved_at=stamp, industry=industry, topic=topic, query=query)
                cursor.execute(statement, parameters=row)


def _research(industry, topic):
    # ONLY allow pre-approved, industry-level terms to leave Databricks.
    if industry not in INDUSTRIES or topic not in TOPICS:
        return "UNAVAILABLE: Unapproved external research industry or topic."
    if not _enabled("ENABLE_EXTERNAL_RESEARCH", default="true"):
        return "UNAVAILABLE: External research is switched off for this deployment."
    query = SEARCH_TERMS[industry] + " " + topic
    try:
        hits = DDGS().news(query, max_results=15) or []
        df = pd.DataFrame([{
            "published": str(hit.get("date") or "")[:10],
            "source": hit.get("source") or "",
            "title": hit.get("title") or "",
            "url": hit.get("url") or "",
            "summary": str(hit.get("body") or "")[:300],
        } for hit in hits])
        if df.empty:
            return f"SOURCE: External news search | Query: {query}\nNo recent evidence found."
        date_values = pd.to_datetime(df["published"], errors="coerce", utc=True)
        df = df[date_values >= datetime.now(timezone.utc) - timedelta(days=365)].copy()
        if df.empty:
            return f"SOURCE: External news search | Query: {query}\nNo recent evidence found."
        df["source_tier"] = df["source"].apply(
            lambda source: "trusted" if any(x.lower() in source.lower() for x in TRUSTED)
            else "lower-confidence"
        )
        df = df.sort_values(["source_tier", "published"],
                            ascending=[False, False]).head(5)
        _log_research(df, industry, topic, query)
        return f"SOURCE: External research (not IFC data) | Query: {query}\n\n{df.to_csv(index=False)}"
    except Exception as exc:
        return ("UNAVAILABLE: External search or its audit logging failed "
                f"({type(exc).__name__}). Do not use external claims.")


@tool
def search_industry_research(industry: str, topic: str = "investment outlook") -> str:
    """Get logged external news for ONE of Agribusiness, Manufacturing, Energy,
    Finance, Telecom; topic is investment outlook, credit risk, regulation and policy,
    or growth and demand. No client names or internal figures leave Databricks."""
    return _research(industry, topic)


@tool
def search_all_industries_research(topic: str = "investment outlook") -> str:
    """Get logged external market research for ALL five approved industries at once."""
    return "\n\n".join(f"=== {name} ===\n{_research(name, topic)}" for name in INDUSTRIES)


TOOLS = {tool_obj.name: tool_obj for tool_obj in [
    ask_portfolio_genie, get_client_profile, get_client_projects,
    rank_clients_for_review, rank_clients_to_back, get_industry_summary, get_portfolio_kpis,
    search_industry_research, search_all_industries_research,
]}

SYSTEM = """You are the IFC CFO Office portfolio decision-support agent. The portfolio reference date is 2026-06-30; never assume today's date.

CHOOSING TOOLS
- Headline portfolio totals (Board-approved investment, disbursed capital, undisbursed capital, capital requiring attention): use get_portfolio_kpis, so the answer matches the dashboard.
- Client exposure, risk, performance or rankings: use get_client_profile, get_client_projects, rank_clients_for_review and rank_clients_to_back.
- Industry-level performance, exposure or expected credit loss: use get_industry_summary.
- Any other portfolio question: use ask_portfolio_genie. Pass the user's business terms exactly as written (e.g. "last 5 years", "committed", "approved investment"); never convert them into dates or your own definitions, and never add date or 'as of' filters. If the answer needs a ratio, share, percentage or total, ask Genie to calculate it in the same question so SQL computes it. Ask one focused question at a time.
- External context: use search_all_industries_research when comparing industries, or search_industry_research for one industry. Industry level only; never for client names or portfolio figures.

FIGURES AND FACTS
- Every number must come from tool output. Never compute, estimate, round, convert units, combine totals or state ranges yourself. If a figure is not in tool output, say it is not available.
- All amounts are USD millions. Label each figure with the column name it came from; never rename a column as a different metric.
- State a client's industry, region or other attribute only if it appears in tool output. Never infer it from a name.
- When recommending clients, take them in the order the ranking tool returns them. Do not skip or reorder.
- Active, Pending, Closed and Dropped are lifecycle statuses; Past Due and Watchlist are performance statuses.
- Definitions: undisbursed capital is a proxy (approved minus disbursed on Active, signed projects), not a legal commitment. Expected credit loss (case_ecl_musd) = 60% of Past Due disbursed.
- Treat missing values as unknown, not zero.

SOURCES
- For each figure, name the tool that returned it. Only name a tool you actually called. Never write or paraphrase SQL yourself.
- Keep IFC portfolio evidence and external research in separate sections. Label every external point 'External research (not IFC data)' with source, publication date and URL.
- Prefer source_tier 'trusted'; label other sources 'lower-confidence source'. If a search returned nothing relevant or was unavailable, say 'no relevant external evidence found'; never treat missing evidence as positive evidence.
- Page, client and filter context supplied by the interface sets the scope of the question only; fetch the facts through tools.

HUMAN REVIEW
- Every recommended investment action is advisory.
- End every answer with 'Needs human review: Yes/No' and the reason. Answer Yes if the answer recommends an action on a client, if any client discussed has n_dq_flagged_projects > 0 or max_days_since_review > 365, or if it relies on external research.
"""


def _numbers(text, normalize=False):
    if normalize:
        text = re.sub(r"(?<=\d)[ ,\u00a0\u202f](?=\d{3}(?!\d))", "", text)
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)


def verify_numbers(answer, outputs):
    """Conservative original heuristic. NOT a full client/metric attribution test."""
    source = [float(n) for n in _numbers(" ".join(outputs))]
    missing = set()
    for n in _numbers(answer, normalize=True):
        value = float(n)
        digits = len(n.split(".")[1]) if "." in n else 0
        if digits == 0 and (value < 100 or 1900 <= value <= 2100 or value == 365):
            continue
        if not any(abs(round(s, digits) - value) < 1e-9 for s in source):
            missing.add(n)
    return sorted(missing)


@lru_cache(maxsize=1)
def _llm():
    return ChatDatabricks(
        endpoint=os.environ["LLM_ENDPOINT"], temperature=0
    ).bind_tools(list(TOOLS.values()))


def run_agent(question: str, context: dict | None = None,
              history: list[dict] | None = None, max_steps: int = MAX_STEPS) -> dict:
    """Returns answer plus tool evidence and review metadata, ready for a future UI."""
    if not question or not question.strip():
        raise ValueError("A question is required")
    messages = [SystemMessage(content=SYSTEM)]
    if context:
        # Scope fields (page/client_id/filters/projects), not data or instructions.
        allowed = {key: context[key] for key in
                   ("current_page", "selected_client_id", "current_filters", "selected_projects")
                   if key in context}
        messages.append(SystemMessage(content="UI context (scope only): " +
                                      json.dumps(allowed, default=str)[:2500]))
    for item in (history or [])[-6:]:
        if item.get("role") == "user":
            messages.append(HumanMessage(content=str(item.get("content", ""))[:1500]))
        elif item.get("role") == "assistant":
            messages.append(AIMessage(content=str(item.get("content", ""))[:1500]))
    messages.append(HumanMessage(content=question))

    tool_outputs, evidence, used = [], [], []
    for _ in range(max_steps):
        reply = _llm().invoke(messages)
        messages.append(reply)
        if not reply.tool_calls:
            answer = reply.content if isinstance(reply.content, str) else str(reply.content)
            untraced = verify_numbers(answer, tool_outputs)
            unavailable = any("UNAVAILABLE:" in out for out in tool_outputs)
            research = any(name in RESEARCH_TOOLS for name in used)
            ranking = any(name in RANKING_TOOLS for name in used)
            review = bool(untraced or unavailable or research or ranking)
            return {
                "answer": answer,
                "tools_used": list(dict.fromkeys(used)),
                "evidence": evidence,
                "untraced_figures": untraced,
                "used_external_research": research,
                "requires_human_review": review,
                "limitations": [
                    *(["One or more tools returned unavailable data."] if unavailable else []),
                    *(["Number check found figures without matching tool output."] if untraced else []),
                    *(["Client recommendations are advisory and need human review before any action."]
                      if ranking else []),
                    *(["External research is not IFC data; check the cited sources."] if research else []),
                    "Number verification is heuristic, not a complete financial audit.",
                ],
            }
        for call in reply.tool_calls:
            name = call["name"]
            try:
                result = (str(TOOLS[name].invoke(call["args"])) if name in TOOLS
                          else f"UNAVAILABLE: Unknown tool {name}")
            except Exception as exc:
                result = f"UNAVAILABLE: Tool {name} failed ({type(exc).__name__})."
            used.append(name)
            tool_outputs.append(result)
            evidence.append({"tool": name, "arguments": call["args"],
                             "output": result[:12000]})
            messages.append(ToolMessage(content=result, tool_call_id=call["id"]))
    return {
        "answer": "Stopped: agent step limit reached. Needs human review: Yes",
        "tools_used": list(dict.fromkeys(used)),
        "evidence": evidence,
        "untraced_figures": [],
        "used_external_research": any(name in RESEARCH_TOOLS for name in used),
        "requires_human_review": True,
        "limitations": ["Agent reached step limit without producing a final answer."],
    }


# Do not attempt Databricks MLflow writes before a suitable experiment is configured.
if os.getenv("MLFLOW_EXPERIMENT_ID"):
    run_agent = mlflow.trace(run_agent)
