# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 03_build_agent: IFC Portfolio Decision Support Agent
# MAGIC
# MAGIC A tool-calling agent for the IFC CFO Office. It coordinates:
# MAGIC
# MAGIC | Tool | Used for | Backed by |
# MAGIC |---|---|---|
# MAGIC | `ask_portfolio_genie` | Ad hoc portfolio questions | Genie agent (SQL on validated tables) |
# MAGIC | `get_client_profile`, `get_client_projects` | Client exposure and evidence | Unity Catalog functions in `workspace.ifc_agent` |
# MAGIC | `rank_clients_for_review`, `rank_clients_to_back` | Client rankings | Unity Catalog functions |
# MAGIC | `get_industry_summary` | Industry performance (Active projects) | Unity Catalog function |
# MAGIC | `search_industry_research`, `search_all_industries_research` | External industry context | Live news search, logged to `workspace.ifc_agent.research_log` |
# MAGIC
# MAGIC **Design principle:** every fact the Board reads comes from a tool, never from the model.
# MAGIC The model plans, chooses tools and writes; SQL does the arithmetic.
# MAGIC
# MAGIC **Run order:** run all cells top to bottom. Requires `02_agent_capabilities/capabilities` to have been run first.

# COMMAND ----------

# MAGIC %pip install -U langgraph langgraph-prebuilt langchain langchain-core databricks-langchain mlflow ddgs
# MAGIC dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Configuration

# COMMAND ----------

GENIE_SPACE_ID = "REPLACE_WITH_GENIE_SPACE_ID"   # Genie agent > Configure > About > Agent ID
LLM_ENDPOINT   = "databricks-gpt-oss-120b"
MAX_STEPS      = 15

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Tools

# COMMAND ----------

import re
from datetime import datetime, timezone

import mlflow
import pandas as pd
from databricks_ai_bridge.genie import Genie
from databricks_langchain import ChatDatabricks
from ddgs import DDGS
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool


def _run(query, **params):
    """Run a governed SQL function and return its result with a SOURCE line for traceability."""
    data = spark.sql(query, args=params).toPandas().to_csv(index=False)
    return f"SOURCE: {query} | parameters: {params}\n\n{data}"


# ---- Genie: ad hoc portfolio questions --------------------------------------------------
genie = Genie(GENIE_SPACE_ID)


@tool
def ask_portfolio_genie(question: str) -> str:
    """Ask the IFC Portfolio Analytics Genie agent an ad hoc portfolio data question
    (investment amounts, regions, countries, products, status, timelines).
    Returns the SQL used and the result. Amounts are USD millions."""
    r = genie.ask_question(question)
    return f"SOURCE: Genie agent | SQL used:\n{r.query}\n\nResult:\n{r.result}"


# ---- Client tools: fixed, governed calculations ----------------------------------------
@tool
def get_client_profile(client: str) -> str:
    """Exposure, risk and performance summary for one IFC client (name or client ID). USD millions."""
    return _run("SELECT * FROM workspace.ifc_agent.get_client_profile(:c)", c=client)


@tool
def rank_clients_for_review(top_n: int = 5) -> str:
    """Clients of most concern, ranked by expected credit loss (60% of Past Due disbursed) then Watchlist exposure."""
    return _run("SELECT * FROM workspace.ifc_agent.rank_clients_for_review(:n)", n=top_n)


@tool
def rank_clients_to_back(top_n: int = 5) -> str:
    """Strongest clients: 3+ active projects, no Past Due / Watchlist / loss exits, lowest risk rating."""
    return _run("SELECT * FROM workspace.ifc_agent.rank_clients_to_back(:n)", n=top_n)


@tool
def get_client_projects(client: str) -> str:
    """Project-level detail for one client: status, performance, risk rating, approved and disbursed amounts."""
    return _run("SELECT * FROM workspace.ifc_agent.get_client_projects(:c)", c=client)


@tool
def get_industry_summary() -> str:
    """Portfolio performance by industry on ACTIVE projects: approved, disbursed, undisbursed,
    Watchlist and Past Due disbursed, expected credit loss, and ECL as % of active disbursed."""
    return _run("SELECT * FROM workspace.ifc_agent.get_industry_summary() "
                "ORDER BY ecl_pct_of_active_disbursed DESC")


# ---- External research: industry level only, logged ------------------------------------
INDUSTRIES = ["Agribusiness", "Manufacturing", "Energy", "Finance", "Telecom"]
TOPICS = ["investment outlook", "credit risk", "regulation and policy", "growth and demand"]
QUERIES = {
    "Agribusiness":  "agribusiness food agriculture emerging markets",
    "Manufacturing": "manufacturing industrial sector emerging markets",
    "Energy":        "energy power renewables emerging markets",
    "Finance":       "banks financial sector emerging markets",
    "Telecom":       "telecom digital infrastructure emerging markets",
}
# Sources the CFO Office treats as trusted. A governance choice: edit to suit.
TRUSTED = ["Reuters", "Bloomberg", "Financial Times", "CNBC", "The Economist", "Wall Street Journal",
           "World Bank", "IMF", "IEA", "S&P Global", "Moody's", "Fitch", "McKinsey", "Nikkei", "BBC"]


def _research(industry: str, topic: str) -> str:
    # Guardrail in code: only fixed industries and topics can be sent to the external service,
    # so client names and portfolio figures can never leave the workspace.
    if industry not in INDUSTRIES or topic not in TOPICS:
        return f"Rejected. industry must be one of {INDUSTRIES} and topic one of {TOPICS}."
    query = f"{QUERIES[industry]} {topic}"
    try:
        hits = DDGS().news(query, max_results=15)
    except Exception as e:  # search service unavailable or rate-limited
        return f"SOURCE: external news search | query: {query}\n\nSearch unavailable ({type(e).__name__})."
    df = pd.DataFrame([{"published": (r.get("date") or "")[:10], "source": r.get("source"),
                        "title": r.get("title"), "url": r.get("url"),
                        "summary": (r.get("body") or "")[:300]} for r in hits])
    if not df.empty:
        cutoff = (datetime.now(timezone.utc) - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
        df = df[df["published"] >= cutoff].copy()                      # last 12 months only
        df["source_tier"] = df["source"].fillna("").apply(
            lambda s: "trusted" if any(t.lower() in s.lower() for t in TRUSTED) else "other")
        df = df.sort_values(["source_tier", "published"], ascending=[False, False]).head(5)
    if df.empty:
        return (f"SOURCE: external news search | query: {query}\n\n"
                "No relevant external evidence found in the last 12 months.")
    log = df.assign(retrieved_at=datetime.now(timezone.utc).isoformat(),
                    industry=industry, topic=topic, query=query)
    (spark.createDataFrame(log).write.mode("append").option("mergeSchema", "true")
          .saveAsTable("workspace.ifc_agent.research_log"))            # audit trail
    return f"SOURCE: external news search (not IFC data) | query: {query}\n\n{df.to_csv(index=False)}"


@tool
def search_industry_research(industry: str, topic: str = "investment outlook") -> str:
    """Search recent EXTERNAL news and market commentary on ONE industry in emerging markets.
    industry must be one of: Agribusiness, Manufacturing, Energy, Finance, Telecom.
    topic must be one of: investment outlook, credit risk, regulation and policy, growth and demand.
    Returns articles from the last 12 months with source, date, URL and source_tier. Not IFC data."""
    return _research(industry, topic)


@tool
def search_all_industries_research(topic: str = "investment outlook") -> str:
    """Search recent EXTERNAL news and market commentary for ALL five industries at once.
    Use this whenever industries are being compared.
    topic must be one of: investment outlook, credit risk, regulation and policy, growth and demand."""
    return "\n\n".join(f"=== {i} ===\n{_research(i, topic)}" for i in INDUSTRIES)


TOOLS = {t.name: t for t in [
    ask_portfolio_genie, get_client_profile, rank_clients_for_review, rank_clients_to_back,
    get_client_projects, get_industry_summary, search_industry_research, search_all_industries_research,
]}
RESEARCH_TOOLS = {"search_industry_research", "search_all_industries_research"}
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))
print("Tools registered:", list(TOOLS))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Instructions

# COMMAND ----------

SYSTEM = """You are the IFC CFO Office portfolio decision-support agent. The portfolio reference date is 2026-06-30; never assume today's date.

CHOOSING TOOLS
- Client exposure, risk, performance or rankings: use the client tools (get_client_profile, get_client_projects, rank_clients_for_review, rank_clients_to_back).
- Industry-level performance, exposure or expected credit loss: use get_industry_summary.
- Any other portfolio question: use ask_portfolio_genie. Pass the user's business terms exactly as written (e.g. "last 5 years", "committed", "approved investment"). Never convert them into dates or your own definitions, and never add date or 'as of' filters. Ask one focused question at a time.
- External context: use search_all_industries_research when comparing industries, or search_industry_research for one industry. Industry level only; never for client names or portfolio figures.

FIGURES AND FACTS
- Every number must come from tool output. Never compute, estimate, round, convert units, combine totals or state ranges yourself. If a figure is not in tool output, say it is not available.
- All amounts are USD millions. Label each figure with the column name it came from; never rename a column as a different metric.
- State a client's industry, country or other attribute only if it appears in tool output. Never infer it from a name.
- When recommending clients, take them in the order the ranking tool returns them. Do not skip or reorder.
- Definitions: undisbursed = approved minus disbursed on Active projects. Expected credit loss (ECL) = 60% of Past Due disbursed.

SOURCES
- For each figure, name the tool that returned it and quote its SOURCE line. Only name a tool you actually called. Never write or paraphrase SQL yourself.
- Keep IFC portfolio evidence and external research in separate sections. Label every external point 'External research (not IFC data)' with source, publication date and URL.
- Prefer source_tier 'trusted'; label any other source 'lower-confidence source'. Describe a search only if you ran it. If nothing relevant was found, say 'no relevant external evidence found'; never treat missing evidence as positive evidence.

HUMAN REVIEW
- End every answer with 'Needs human review: Yes/No' and the reason. Answer Yes if any client discussed has n_dq_flagged_projects > 0 or max_days_since_review > 365, or if the answer relies on external research."""

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Agent loop, tracing and automated checks
# MAGIC
# MAGIC The loop: the model reads the question and either answers or asks for a tool; the code runs the tool
# MAGIC and hands the result back; repeat. Every model decision and tool call is recorded in the MLflow trace.
# MAGIC
# MAGIC Two checks run in code after the model answers (they do not depend on the model's judgement):
# MAGIC 1. **Number check:** every figure in the answer must appear in tool output.
# MAGIC 2. **External research check:** any answer that used external research is flagged for review.
# MAGIC
# MAGIC *Known limits:* the number check does not catch a real figure attached to the wrong client, or whole
# MAGIC numbers under 100. It reduces the risk of invented figures; it does not replace human review.

# COMMAND ----------

def _numbers(text, strip_separators=False):
    if strip_separators:   # written answers only: 5 543.9 or 5,543.9 -> 5543.9
        text = re.sub(r"(?<=\d)[ ,  ](?=\d{3}(?!\d))", "", text)
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)


def verify_numbers(answer, tool_outputs):
    """Return the figures in the answer that cannot be found in any tool output."""
    source = [float(n) for n in _numbers(" ".join(tool_outputs))]
    untraced = set()
    for n in _numbers(answer, strip_separators=True):
        v = float(n)
        d = len(n.split(".")[1]) if "." in n else 0
        if d == 0 and (v < 100 or 1900 <= v <= 2100 or v == 365):   # skip small counts, years, thresholds
            continue
        if not any(abs(round(s, d) - v) < 1e-9 for s in source):
            untraced.add(n)
    return sorted(untraced)


@mlflow.trace
def run_agent(question: str, max_steps: int = MAX_STEPS) -> str:
    msgs, outputs, used = [SystemMessage(SYSTEM), HumanMessage(question)], [], []
    for step in range(1, max_steps + 1):
        with mlflow.start_span(name=f"model_decides_step_{step}", span_type="LLM") as s:
            ai = llm.invoke(msgs)
            s.set_outputs({"tool_calls": [c["name"] for c in ai.tool_calls] or "final answer"})
        msgs.append(ai)

        if not ai.tool_calls:                                           # final answer
            answer = ai.content if isinstance(ai.content, str) else str(ai.content)
            with mlflow.start_span(name="automated_checks", span_type="PARSER") as s:
                untraced = verify_numbers(answer, outputs)
                used_research = any(t in RESEARCH_TOOLS for t in used)
                s.set_outputs({"untraced_figures": untraced, "used_external_research": used_research,
                               "tools_used": used})
            lines = [
                "- Number check: " + ("all figures traced to tool output." if not untraced else
                                      f"{len(untraced)} figure(s) NOT found in tool output: {', '.join(untraced)}."),
                "- External research used: " + ("yes." if used_research else "no."),
                "- Tools called: " + (", ".join(dict.fromkeys(used)) or "none") + ".",
            ]
            if untraced or used_research:
                lines.append("- **Needs human review: Yes** (set by automated checks).")
            return f"{answer}\n\n---\n**Automated checks**\n" + "\n".join(lines)

        for call in ai.tool_calls:
            with mlflow.start_span(name=call["name"], span_type="TOOL") as s:
                s.set_inputs(call["args"])
                if call["name"] in TOOLS:
                    result = str(TOOLS[call["name"]].invoke(call["args"]))
                else:
                    result = f"Unknown tool '{call['name']}'. Available: {list(TOOLS)}"
                s.set_outputs(result[:2000])
            used.append(call["name"])
            outputs.append(result)
            msgs.append(ToolMessage(result, tool_call_id=call["id"]))

    return "Stopped: step limit reached. Needs human review: Yes"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Test questions
# MAGIC Each cell asks the agent one question. Open the **MLflow Trace** under each output to see the steps.

# COMMAND ----------

# Genie only: ad hoc portfolio question (expect Sub-Saharan Africa 15,240.2 across 458 projects)
print(run_agent("Which regions received the most IFC loan investment in the last 5 years?"))

# COMMAND ----------

# Client tools: clients of most concern
print(run_agent("Which three clients should the CFO be most concerned about, and how much "
                "disbursed and undisbursed exposure does each carry?"))

# COMMAND ----------

# WS3: four-client recommendation
print(run_agent(
    "Ahead of the Board risk review, analyse IFC's client relationships. "
    "Recommend the two clients IFC should continue to invest in and the two whose exposure "
    "it should reduce or place under review. For each, give the evidence (risk rating, "
    "performance, expected credit loss) and quantify the exposure affected, including "
    "undisbursed commitments. Use project-level detail to support each choice."))

# COMMAND ----------

# WS3 extension: industry view with external research
print(run_agent(
    "Which industry should IFC prioritize for new commitments and which should it approach with caution? "
    "Use portfolio performance by industry and external research, and say whether this changes the view "
    "on the two clients of most concern."))