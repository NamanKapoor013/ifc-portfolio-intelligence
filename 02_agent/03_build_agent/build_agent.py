# Databricks notebook source
# MAGIC %pip install -U langgraph langgraph-prebuilt langchain langchain-core databricks-langchain mlflow ddgs
# MAGIC dbutils.library.restartPython()

# COMMAND ----------

import mlflow
from databricks_langchain import ChatDatabricks
from databricks_ai_bridge.genie import Genie
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage

GENIE_SPACE_ID = "REPLACE_WITH_GENIE_SPACE_ID"
LLM_ENDPOINT   = "databricks-gpt-oss-120b"

genie = Genie(GENIE_SPACE_ID)

@tool
def ask_portfolio_genie(question: str) -> str:
    """Ask the IFC Portfolio Analytics Genie agent a portfolio data question
    (investment amounts, regions, industries, products, status, timelines).
    Returns the SQL used and the result. Amounts are USD millions."""
    r = genie.ask_question(question)
    return f"SQL used:\n{r.query}\n\nResult:\n{r.result}"

SYSTEM = """You are the IFC CFO Office portfolio decision-support agent.
- For any portfolio figure, call a tool. Never calculate or estimate numbers yourself.
- When calling ask_portfolio_genie, pass the user's business terms EXACTLY as written
  (e.g. "last 5 years", "committed", "approved investment"). Never convert them into
  specific dates or your own definitions: Genie holds the official definitions.
- The portfolio reference date is 2026-06-30. Never assume today's date.
- Ask Genie one focused question at a time; do not repeat a question already answered.
- All amounts are USD millions.
- For each figure, state the tool used, the SQL or definition applied, and any data-quality caveat.
- End every answer with 'Needs human review: Yes/No' and the reason."""

TOOLS = {t.name: t for t in [ask_portfolio_genie]}
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

@mlflow.trace
def run_agent(question: str, max_steps: int = 6):
    msgs = [SystemMessage(SYSTEM), HumanMessage(question)]
    for _ in range(max_steps):
        ai = llm.invoke(msgs)
        msgs.append(ai)
        if not ai.tool_calls:                      # no more tools needed, so this is the final answer
            return ai.content
        for call in ai.tool_calls:                 # run each tool the model asked for
            result = TOOLS[call["name"]].invoke(call["args"])
            msgs.append(ToolMessage(str(result), tool_call_id=call["id"]))
    return "Stopped: step limit reached. Needs human review: Yes"

print(run_agent("Which regions received the most IFC loan investment in the last 5 years, "
                "and what should the CFO take from it?"))

# COMMAND ----------

def _run(query, **params):
    data = spark.sql(query, args=params).toPandas().to_csv(index=False)
    return f"SOURCE: {query} | parameters: {params}\n\n{data}"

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
    """Strongest clients: 3+ active projects, no Past Due/Watchlist/loss exits, lowest risk rating."""
    return _run("SELECT * FROM workspace.ifc_agent.rank_clients_to_back(:n)", n=top_n)

@tool
def get_client_projects(client: str) -> str:
    """Project-level detail for one client: status, performance, risk rating, approved and disbursed amounts."""
    return _run("SELECT * FROM workspace.ifc_agent.get_client_projects(:c)", c=client)

TOOLS = {t.name: t for t in [ask_portfolio_genie, get_client_profile, rank_clients_for_review,
                             rank_clients_to_back, get_client_projects]}
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

SYSTEM += """
- Quote sources exactly as given in the tool's SOURCE line. Never write, guess or paraphrase SQL yourself.
- For client questions (exposure, risk, performance, rankings) use the client tools, not Genie.
- 'Undisbursed' = approved minus disbursed on Active projects. ECL = 60% of Past Due disbursed.
- Set 'Needs human review: Yes' if a client has n_dq_flagged_projects > 0 or max_days_since_review > 365."""

print(run_agent("Which three clients should the CFO be most concerned about, and how much "
                "disbursed and undisbursed exposure does each carry?"))

# COMMAND ----------

SYSTEM += """
- Report only numbers that appear in tool output. Never compute percentages, sums, counts or
  combined totals yourself. If a figure is not in the tool output, say it is not available.
- Name the tool that actually returned each figure (the function in its SOURCE line)."""

# COMMAND ----------

import re

def _numbers(text):
    text = re.sub(r"(?<=\d)[ ,\u00a0\u202f](?=\d{3}(?!\d))", "", text)   # 5 543.9 or 5,543.9 -> 5543.9
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)

def verify_numbers(answer, tool_outputs):
    source = [float(n) for n in _numbers(" ".join(tool_outputs))]
    untraced = set()
    for n in _numbers(answer):
        v = float(n)
        d = len(n.split(".")[1]) if "." in n else 0
        if d == 0 and (v < 100 or 1900 <= v <= 2100 or v == 365):   # skip small counts, years, thresholds
            continue
        if not any(abs(round(s, d) - v) < 1e-9 for s in source):
            untraced.add(n)
    return sorted(untraced)

SYSTEM += """
- Report figures exactly as they appear in tool output, in USD millions. Do not round, convert to billions, or use '≈'.
- When recommending clients, take them in the order the ranking tool returns them. Do not skip or reorder."""

@mlflow.trace
def run_agent(question: str, max_steps: int = 15):
    msgs, outputs = [SystemMessage(SYSTEM), HumanMessage(question)], []
    for _ in range(max_steps):
        ai = llm.invoke(msgs)
        msgs.append(ai)
        if not ai.tool_calls:
            answer = ai.content if isinstance(ai.content, str) else str(ai.content)
            bad = verify_numbers(answer, outputs)
            check = ("All figures traced to tool output." if not bad else
                     f"{len(bad)} figure(s) NOT found in tool output: {', '.join(bad)}. Needs human review: Yes")
            return f"{answer}\n\n---\n**Automated number check:** {check}"
        for call in ai.tool_calls:
            result = str(TOOLS[call["name"]].invoke(call["args"]))
            outputs.append(result)
            msgs.append(ToolMessage(result, tool_call_id=call["id"]))
    return "Stopped: step limit reached. Needs human review: Yes"

# COMMAND ----------

def _numbers(text, strip_separators=False):
    if strip_separators:   # only for the written answer: 5 543.9 or 5,543.9 -> 5543.9
        text = re.sub(r"(?<=\d)[ ,\u00a0\u202f](?=\d{3}(?!\d))", "", text)
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)

def verify_numbers(answer, tool_outputs):
    source = [float(n) for n in _numbers(" ".join(tool_outputs))]            # raw tool data, untouched
    untraced = set()
    for n in _numbers(answer, strip_separators=True):
        v = float(n)
        d = len(n.split(".")[1]) if "." in n else 0
        if d == 0 and (v < 100 or 1900 <= v <= 2100 or v == 365):            # skip small counts, years, thresholds
            continue
        if not any(abs(round(s, d) - v) < 1e-9 for s in source):
            untraced.add(n)
    return sorted(untraced)

# COMMAND ----------

SYSTEM += """
- Only name a tool as a source if you actually called it in this conversation."""

# COMMAND ----------

print(run_agent(
    "Ahead of the Board risk review, analyse IFC's client relationships. "
    "Recommend the two clients IFC should continue to invest in and the two whose exposure "
    "it should reduce or place under review. For each, give the evidence (risk rating, "
    "performance, expected credit loss) and quantify the exposure affected, including "
    "undisbursed commitments. Use project-level detail to support each choice.",
    max_steps=15
))

# COMMAND ----------

@mlflow.trace
def run_agent(question: str, max_steps: int = 15):
    msgs, outputs = [SystemMessage(SYSTEM), HumanMessage(question)], []
    for step in range(1, max_steps + 1):
        with mlflow.start_span(name=f"model_decides_step_{step}", span_type="LLM") as s:
            ai = llm.invoke(msgs)
            s.set_outputs({"tool_calls": [c["name"] for c in ai.tool_calls] or "final answer"})
        msgs.append(ai)
        if not ai.tool_calls:
            answer = ai.content if isinstance(ai.content, str) else str(ai.content)
            with mlflow.start_span(name="automated_number_check", span_type="PARSER") as s:
                bad = verify_numbers(answer, outputs)
                s.set_outputs({"untraced_figures": bad})
            check = ("All figures traced to tool output." if not bad else
                     f"{len(bad)} figure(s) NOT found in tool output: {', '.join(bad)}. Needs human review: Yes")
            return f"{answer}\n\n---\n**Automated number check:** {check}"
        for call in ai.tool_calls:
            with mlflow.start_span(name=call["name"], span_type="TOOL") as s:
                s.set_inputs(call["args"])
                result = str(TOOLS[call["name"]].invoke(call["args"]))
                s.set_outputs(result[:2000])
            outputs.append(result)
            msgs.append(ToolMessage(result, tool_call_id=call["id"]))
    return "Stopped: step limit reached. Needs human review: Yes"

# COMMAND ----------

print(run_agent(
    "Which two clients are of most concern? Then show how total approved investment "
    "in the last 5 years splits by industry, so the Board can see where these clients sit.",
    max_steps=15
))

# COMMAND ----------

import subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "ddgs"])

from ddgs import DDGS
for r in DDGS().news("emerging markets renewable energy investment outlook", max_results=3):
    print(r.get("date"), "|", r.get("source"), "|", r.get("title"), "|", r.get("url"))

# COMMAND ----------

QUERIES = {
    "Agribusiness":  "agribusiness food agriculture emerging markets",
    "Manufacturing": "manufacturing industrial sector emerging markets",
    "Energy":        "energy power renewables emerging markets",
    "Finance":       "banks financial sector emerging markets",
    "Telecom":       "telecom digital infrastructure emerging markets",
}

@tool
def search_industry_research(industry: str, topic: str = "investment outlook") -> str:
    """Search recent EXTERNAL news and market commentary on an industry in emerging markets.
    industry must be one of: Agribusiness, Manufacturing, Energy, Finance, Telecom.
    topic must be one of: investment outlook, credit risk, regulation and policy, growth and demand.
    Industry level only. Returns dated, sourced articles. This is not IFC data."""
    if industry not in INDUSTRIES or topic not in TOPICS:
        return f"Rejected. industry must be one of {INDUSTRIES} and topic one of {TOPICS}."
    query = f"{QUERIES[industry]} {topic}"
    rows = [{"published": (r.get("date") or "")[:10], "source": r.get("source"),
             "title": r.get("title"), "url": r.get("url"), "summary": (r.get("body") or "")[:300]}
            for r in DDGS().news(query, max_results=6)]
    if not rows:
        return f"SOURCE: external news search | query: {query}\n\nNo results found."
    df = pd.DataFrame(rows)
    log = df.assign(retrieved_at=datetime.now(timezone.utc).isoformat(), industry=industry, topic=topic, query=query)
    spark.createDataFrame(log).write.mode("append").saveAsTable("workspace.ifc_agent.research_log")
    return f"SOURCE: external news search (not IFC data) | query: {query}\n\n{df.to_csv(index=False)}"

TOOLS["search_industry_research"] = search_industry_research
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

SYSTEM += """
- When comparing industries, search external research for ALL five industries before concluding.
- Describe a search result only if you ran that search. If a search returned nothing relevant, say 'no relevant external evidence found'. Never treat missing evidence as positive evidence.
- Compare industries on expected credit loss as a share of disbursed, not only in dollars.
- Do not add date or 'as of' filters to a question unless the user asks for them.
- Do not state ranges or approximations; quote exact tool figures."""

# COMMAND ----------

TRUSTED = ["Reuters", "Bloomberg", "Financial Times", "CNBC", "The Economist", "Wall Street Journal",
           "World Bank", "IMF", "IEA", "S&P Global", "Moody's", "Fitch", "McKinsey", "Nikkei", "BBC"]

@tool
def search_industry_research(industry: str, topic: str = "investment outlook") -> str:
    """Search recent EXTERNAL news and market commentary on an industry in emerging markets.
    industry must be one of: Agribusiness, Manufacturing, Energy, Finance, Telecom.
    topic must be one of: investment outlook, credit risk, regulation and policy, growth and demand.
    Industry level only. Returns articles from the last 12 months with source, date, URL and a
    source_tier (trusted / other). This is not IFC data."""
    if industry not in INDUSTRIES or topic not in TOPICS:
        return f"Rejected. industry must be one of {INDUSTRIES} and topic one of {TOPICS}."
    query = f"{QUERIES[industry]} {topic}"
    rows = [{"published": (r.get("date") or "")[:10], "source": r.get("source"),
             "title": r.get("title"), "url": r.get("url"), "summary": (r.get("body") or "")[:300]}
            for r in DDGS().news(query, max_results=15)]
    df = pd.DataFrame(rows)
    if not df.empty:
        cutoff = (datetime.now(timezone.utc) - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
        df = df[df["published"] >= cutoff]                                   # last 12 months only
        df["source_tier"] = df["source"].fillna("").apply(
            lambda s: "trusted" if any(t.lower() in s.lower() for t in TRUSTED) else "other")
        df = df.sort_values(["source_tier", "published"], ascending=[False, False]).head(5)
    if df.empty:
        return f"SOURCE: external news search | query: {query}\n\nNo relevant external evidence found in the last 12 months."
    log = df.assign(retrieved_at=datetime.now(timezone.utc).isoformat(), industry=industry, topic=topic, query=query)
    spark.createDataFrame(log).write.mode("append").option("mergeSchema", "true").saveAsTable("workspace.ifc_agent.research_log")
    return f"SOURCE: external news search (not IFC data) | query: {query}\n\n{df.to_csv(index=False)}"

TOOLS["search_industry_research"] = search_industry_research
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

SYSTEM += """
- Prefer external sources with source_tier 'trusted'. If you cite an 'other' source, label it 'lower-confidence source'.
- Any answer that relies on external research must end with 'Needs human review: Yes'."""

# COMMAND ----------

SYSTEM += """
- State a client's industry, country or any other attribute only if it appears in tool output
  (e.g. primary_industry). Never infer an attribute from a client's name or from context."""

# COMMAND ----------

@tool
def get_industry_summary() -> str:
    """Portfolio performance by industry on ACTIVE projects: approved, disbursed, undisbursed,
    Watchlist and Past Due disbursed, expected credit loss, and ECL as % of active disbursed."""
    return _run("SELECT * FROM workspace.ifc_agent.get_industry_summary() ORDER BY ecl_pct_of_active_disbursed DESC")

TOOLS["get_industry_summary"] = get_industry_summary
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

SYSTEM += """
- For industry-level performance, exposure or expected credit loss, use get_industry_summary, not Genie.
- Label each figure with the exact column name it came from. Never rename a column as a different metric."""

# COMMAND ----------

import pandas as pd
from datetime import datetime, timezone
from ddgs import DDGS

INDUSTRIES = ["Agribusiness", "Manufacturing", "Energy", "Finance", "Telecom"]
TOPICS     = ["investment outlook", "credit risk", "regulation and policy", "growth and demand"]

@tool
def search_industry_research(industry: str, topic: str = "investment outlook") -> str:
    """Search recent EXTERNAL news and market commentary on an industry in emerging markets.
    industry must be one of: Agribusiness, Manufacturing, Energy, Finance, Telecom.
    topic must be one of: investment outlook, credit risk, regulation and policy, growth and demand.
    Industry level only. Returns dated, sourced articles. This is not IFC data."""
    if industry not in INDUSTRIES or topic not in TOPICS:      # guardrail: nothing else can be sent out
        return f"Rejected. industry must be one of {INDUSTRIES} and topic one of {TOPICS}."
    query = f"emerging markets {industry} sector {topic}"
    rows = [{"published": (r.get("date") or "")[:10], "source": r.get("source"),
             "title": r.get("title"), "url": r.get("url"), "summary": (r.get("body") or "")[:300]}
            for r in DDGS().news(query, max_results=5)]
    if not rows:
        return f"SOURCE: external news search | query: {query}\n\nNo results found."
    df = pd.DataFrame(rows)
    log = df.assign(retrieved_at=datetime.now(timezone.utc).isoformat(), industry=industry, topic=topic, query=query)
    spark.createDataFrame(log).write.mode("append").saveAsTable("workspace.ifc_agent.research_log")   # audit trail
    return f"SOURCE: external news search (not IFC data) | query: {query}\n\n{df.to_csv(index=False)}"

TOOLS["search_industry_research"] = search_industry_research
llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0).bind_tools(list(TOOLS.values()))

SYSTEM += """
- Use search_industry_research only for industry-level context. Never use it for client names or portfolio figures.
- Label every external point as 'External research (not IFC data)' and cite its source, publication date and URL.
- Keep IFC portfolio evidence and external research in separate sections. External research may inform a view; it never changes a portfolio figure."""

print(run_agent(
    "Which industry should IFC prioritize for new commitments and which should it approach with caution? "
    "Use portfolio performance by industry and external research, and say whether this changes the view "
    "on the two clients of most concern.",
    max_steps=15
))