"""Dashboard data: headline KPIs and the client shortlist.

Both come from governed Unity Catalog functions in workspace.ifc_agent, the same functions
the agent calls, so the dashboard and the chat always agree.
"""
from __future__ import annotations
import pandas as pd
import streamlit as st
import agent_backend as agent

KPI_IDS = {
    "board_approved_investment", "disbursed_capital",
    "undisbursed_capital_proxy", "capital_requiring_attention",
}

KPI_SQL = """SELECT metric_id, value_musd, unit, as_of_date, population, method, source,
       quality_flags, limitations, TRUE AS requires_human_review
FROM workspace.ifc_agent.get_portfolio_kpis()
ORDER BY display_order"""

SHORTLIST_SQL = """SELECT r.*, 'Reduce / Review' AS action,
       CONCAT('Active Past Due projects: ', n_active_past_due, '; Watchlist: ', n_active_watchlist,
              '; maximum Active risk rating: ', COALESCE(CAST(max_active_risk_rating AS STRING), 'unknown')) AS rationale,
       TRUE AS requires_human_review
FROM workspace.ifc_agent.rank_clients_for_review(2) r
UNION ALL
SELECT c.* EXCEPT (priority_rank), c.priority_rank + 2 AS priority_rank, 'Continue' AS action,
       CONCAT(n_active_projects, ' Active projects, none Past Due or on the Watchlist; maximum Active risk rating: ',
              CAST(max_active_risk_rating AS STRING)) AS rationale,
       TRUE AS requires_human_review
FROM workspace.ifc_agent.rank_clients_to_back(2) c"""


@st.cache_data(ttl=240, show_spinner=False)
def _kpis() -> pd.DataFrame:
    return agent._sql_dataframe(KPI_SQL)


@st.cache_data(ttl=240, show_spinner=False)
def _rankings() -> pd.DataFrame:
    return agent._sql_dataframe(SHORTLIST_SQL)


def load_dashboard_kpis() -> tuple[pd.DataFrame, str]:
    try:
        frame = _kpis()
        required = {"metric_id", "value_musd", "unit", "as_of_date", "population", "method",
                    "source", "quality_flags", "limitations", "requires_human_review"}
        if not required.issubset(frame.columns):
            return pd.DataFrame(), "KPI query returned unexpected columns"
        if len(frame) != 4 or set(frame["metric_id"]) != KPI_IDS:
            return pd.DataFrame(), "unexpected KPI count or IDs"
        if frame["value_musd"].isna().any():
            return pd.DataFrame(), "a KPI is unavailable because source values are missing"
        return frame, "verified"
    except Exception as exc:
        return pd.DataFrame(), f"KPI query failed ({type(exc).__name__}): {str(exc)[:300]}"


def load_stage4_recommendations() -> tuple[pd.DataFrame, str]:
    try:
        frame = _rankings()
        required = {"client_id", "client_name", "action", "priority_rank", "active_disbursed_musd",
                    "evidence_project_urls", "rationale", "requires_human_review"}
        if not required.issubset(frame.columns):
            return pd.DataFrame(), "shortlist query returned unexpected columns"
        if frame.empty:
            return frame, "no eligible clients"
        if frame["client_id"].isna().any() or frame["client_id"].duplicated().any():
            return pd.DataFrame(), "duplicate or null client IDs"
        actions = frame["action"].astype(str).str.lower()
        if len(frame) != 4 or (actions == "continue").sum() != 2:
            return pd.DataFrame(), "fewer than two eligible clients in a group"
        return frame.sort_values("priority_rank"), "verified"
    except Exception as exc:
        return pd.DataFrame(), f"shortlist query failed ({type(exc).__name__}): {str(exc)[:300]}"
