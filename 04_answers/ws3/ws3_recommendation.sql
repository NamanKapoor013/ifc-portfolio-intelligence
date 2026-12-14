-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Workstream 3: Board recommendation on client relationships
-- MAGIC
-- MAGIC **Prepared for:** IFC Board risk review, by the CFO Office
-- MAGIC **Prepared by:** ANJS Consulting Solution
-- MAGIC **Portfolio reference date:** 2026-06-30 · **Amounts:** USD millions
-- MAGIC
-- MAGIC ## Recommendation
-- MAGIC
-- MAGIC | Action | Client | Industry | Why |
-- MAGIC |---|---|---|---|
-- MAGIC | **Place under review** | Wenhargal Renewables Corp | Energy | 8 of 20 Active projects are Past Due and 4 are on the Watchlist. Expected credit loss of 852.9, the highest of any client. |
-- MAGIC | **Reduce exposure** | Sarel Works Holdings | Manufacturing | 6 of 15 Active projects are Past Due. 9 of 15 carry the worst risk rating (6). Expected credit loss of 796.0. |
-- MAGIC | **Continue investing** | Zansorzen Renewables Corp | Energy | 12 Active projects, all Performing, all rated 1 or 2. No loss exits. |
-- MAGIC | **Continue investing** | Rosar Telecom Holdings | Telecom | 21 Active projects, all Performing, all rated 1 or 2. No loss exits. |
-- MAGIC
-- MAGIC ## Exposure affected
-- MAGIC
-- MAGIC | | Active approved | Active disbursed | Undisbursed (proxy) | Pending proposals | Expected credit loss |
-- MAGIC |---|---|---|---|---|---|
-- MAGIC | Wenhargal Renewables Corp | 3,720.7 | 2,780.7 | 939.9 | 1,063.0 | 852.9 |
-- MAGIC | Sarel Works Holdings | 2,963.1 | 2,314.1 | 649.0 | 993.9 | 796.0 |
-- MAGIC | **Reduce or review, total** | **6,683.8** | **5,094.8** | **1,588.9** | **2,056.9** | **1,648.9** |
-- MAGIC | Zansorzen Renewables Corp | 2,550.4 | 2,003.0 | 483.7 | 1,586.5 | 0.0 |
-- MAGIC | Rosar Telecom Holdings | 2,545.6 | 1,794.9 | 648.6 | 1,850.0 | 0.0 |
-- MAGIC | **Continue, total** | **5,096.0** | **3,797.9** | **1,132.3** | **3,436.5** | **0.0** |
-- MAGIC
-- MAGIC The two clients recommended for reduction or review hold 2,748.2 of Past Due disbursed capital. That is 21.7% of the 12,660.4 Past Due across the whole Active portfolio, from 2 of 351 clients with Active projects.
-- MAGIC
-- MAGIC **What we ask the Board to decide**
-- MAGIC
-- MAGIC 1. **Hold the 1,588.9 of undisbursed capital** to Wenhargal and Sarel until each relationship has been reviewed.
-- MAGIC 2. **Pause the 2,056.9 of Pending proposals** for the same two clients until the review is complete.
-- MAGIC 3. **Set aside 1,648.9** against their Past Due projects, under the Board's 60% loss assumption.
-- MAGIC 4. **Keep disbursing to Zansorzen and Rosar Telecom** (1,132.3 undisbursed) and consider their 3,436.5 of Pending proposals on normal terms.
-- MAGIC
-- MAGIC All four recommendations are advisory. Each needs review by the responsible investment officer before any action.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Evidence
-- MAGIC
-- MAGIC Every figure in this document comes from the governed functions in `workspace.ifc_agent`, the same functions the dashboard and the agent use. The cells below rerun them, so the figures can be checked against live data.
-- MAGIC
-- MAGIC ### Clients of most concern

-- COMMAND ----------

SELECT priority_rank, client_id, client_name, industry, n_active_projects, n_active_past_due, n_active_watchlist,
       max_active_risk_rating, avg_active_risk_rating, active_approved_musd, active_disbursed_musd,
       active_undisbursed_proxy_musd, pending_proposed_musd, past_due_disbursed_musd, watchlist_disbursed_musd,
       case_ecl_musd, case_ecl_pct_of_active_disbursed, n_exited_at_loss, n_dq_flagged_projects, max_days_since_review
FROM workspace.ifc_agent.rank_clients_for_review(5)
ORDER BY priority_rank

-- COMMAND ----------

-- MAGIC %md
-- MAGIC **Wenhargal Renewables Corp (CL-0087): place under review**
-- MAGIC
-- MAGIC - 20 Active projects: 8 Past Due (1,421.5 disbursed), 4 Watchlist (540.6) and 8 Performing (818.6).
-- MAGIC - 17 of the 20 are rated 5 or 6. The average rating is 5.05.
-- MAGIC - Expected credit loss is 852.9, which is 30.7% of its Active disbursed capital.
-- MAGIC - 7 of its 10 Active Category A projects are Past Due or on the Watchlist. These are also among the projects flagged in Workstream 2.
-- MAGIC - It accounts for 64.8% of the expected credit loss in the Energy portfolio (852.9 of 1,315.6).
-- MAGIC - We recommend review, not immediate reduction, because it still has 8 Performing projects and operates in a sector that is otherwise healthy (see the industry view).
-- MAGIC
-- MAGIC **Sarel Works Holdings (CL-0245): reduce exposure**
-- MAGIC
-- MAGIC - 15 Active projects: 6 Past Due (1,326.7 disbursed), 2 Watchlist (466.9) and 7 Performing (520.5).
-- MAGIC - 9 of the 15 carry the worst rating (6). The average rating is 5.53, the weakest of the five clients of most concern.
-- MAGIC - Expected credit loss is 796.0, which is 34.4% of its Active disbursed capital.
-- MAGIC - 2 earlier projects were exited at a loss, and its longest gap since a review is 377 days.
-- MAGIC - It operates in Manufacturing, the industry with the highest expected credit loss in the portfolio.
-- MAGIC - We recommend reduction because the weakness is broad, repeated and in a weak sector.
-- MAGIC
-- MAGIC **Also watched, not recommended for action now:** Bricor Finance Group (expected credit loss 536.0, with 1,103.8 on the Watchlist) is the third client of concern and the most likely to deteriorate next.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ### Strongest client relationships

-- COMMAND ----------

SELECT priority_rank, client_id, client_name, industry, n_active_projects, n_active_past_due, n_active_watchlist,
       max_active_risk_rating, avg_active_risk_rating, active_approved_musd, active_disbursed_musd,
       active_undisbursed_proxy_musd, pending_proposed_musd, n_exited_at_loss, n_dq_flagged_projects, max_days_since_review
FROM workspace.ifc_agent.rank_clients_to_back(5)
ORDER BY priority_rank

-- COMMAND ----------

-- MAGIC %md
-- MAGIC **Zansorzen Renewables Corp (CL-0088): continue investing**
-- MAGIC
-- MAGIC - 12 Active projects in 12 countries, all Performing. 7 are rated 1 and 5 are rated 2.
-- MAGIC - 2,003.0 disbursed with nothing Past Due or on the Watchlist. No loss exits. Reviewed within the last 55 days.
-- MAGIC - It is in the same industry as Wenhargal, which shows the risk sits with the client, not the sector.
-- MAGIC
-- MAGIC **Rosar Telecom Holdings (CL-0324): continue investing**
-- MAGIC
-- MAGIC - 21 Active projects in 18 countries, all Performing. 11 are rated 1 and 10 are rated 2.
-- MAGIC - 1,794.9 disbursed with nothing Past Due or on the Watchlist. No loss exits. Reviewed within the last 85 days.
-- MAGIC - It is the broadest clean relationship in the portfolio by number of projects.
-- MAGIC
-- MAGIC Each of these two clients has 1 project with a data-quality flag. Those records should be checked before new commitments are approved.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ### Project-level detail for the four clients

-- COMMAND ----------

SELECT client_name, performance_status, COUNT(*) AS active_projects,
       ROUND(SUM(total_approved_musd), 1) AS approved_musd, ROUND(SUM(disbursed_musd), 1) AS disbursed_musd,
       COUNT(DISTINCT country) AS countries
FROM workspace.ifc_gold.portfolio_integrated
WHERE status = 'Active' AND client_id IN ('CL-0087', 'CL-0245', 'CL-0088', 'CL-0324')
GROUP BY client_name, performance_status
ORDER BY client_name, performance_status

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Industry view (optional extension)
-- MAGIC
-- MAGIC | Industry | Active disbursed | Expected credit loss | As % of Active disbursed |
-- MAGIC |---|---|---|---|
-- MAGIC | Manufacturing | 24,477.3 | 2,182.4 | 8.9% |
-- MAGIC | Finance | 25,190.0 | 1,709.1 | 6.8% |
-- MAGIC | Telecom | 22,378.8 | 1,378.8 | 6.2% |
-- MAGIC | Energy | 24,879.1 | 1,315.6 | 5.3% |
-- MAGIC | Agribusiness | 22,976.3 | 1,010.2 | 4.4% |
-- MAGIC
-- MAGIC - **Prioritize Agribusiness** for new commitments. It has the lowest expected credit loss in the portfolio.
-- MAGIC - **Approach Manufacturing with caution.** It has the highest, and it remains among the highest even without Sarel (6.3%).
-- MAGIC - **Energy is stronger than it looks.** Without Wenhargal, its expected credit loss falls from 5.3% to 2.1%, the lowest of the five industries. One client accounts for most of the sector's losses.
-- MAGIC
-- MAGIC **External research (not IFC data).** The agent's research tool searched recent news for each industry. It found support for the Energy outlook, including a Reuters report of 2026-11-06 on IEA findings that emerging economies are set to match advanced nations' renewable capacity additions ([link](https://www.reuters.com/business/energy/emerging-economies-set-match-advanced-nations-renewable-capacity-additions-iea-2026-11-06/)), and CNBC coverage of 2026-11-05 on energy demand and of 2026-08-24 on agribusiness. It found no relevant external evidence on Manufacturing. The external research is thin and is a supplement only. The cell below lists every source the agent retrieved, with dates and links.
-- MAGIC
-- MAGIC **Effect on the four-client recommendation: none.** The industry view supports it. Sarel is a weak client in the weakest industry. Wenhargal is a weak client in a healthy industry, which is why we recommend review before reduction. Both clients to continue with are in industries with a sound outlook.

-- COMMAND ----------

SELECT * FROM workspace.ifc_agent.get_industry_summary() ORDER BY ecl_pct_of_active_disbursed DESC

-- COMMAND ----------

-- Energy and Manufacturing with and without the two clients of most concern
SELECT industry,
       ROUND(60 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END) / SUM(disbursed_musd), 1) AS ecl_pct_all_clients,
       ROUND(60 * SUM(CASE WHEN performance_status = 'Past Due' AND client_id NOT IN ('CL-0087', 'CL-0245') THEN disbursed_musd ELSE 0 END)
             / SUM(CASE WHEN client_id NOT IN ('CL-0087', 'CL-0245') THEN disbursed_musd END), 1) AS ecl_pct_excluding_two_clients
FROM workspace.ifc_gold.portfolio_integrated
WHERE status = 'Active'
GROUP BY industry
ORDER BY ecl_pct_all_clients DESC

-- COMMAND ----------

-- Every external source the agent retrieved (audit log)
SELECT published, source, source_tier, industry, title, url
FROM workspace.ifc_agent.research_log
ORDER BY source_tier DESC, published DESC

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## How the recommendation was produced
-- MAGIC
-- MAGIC 1. **The agent** (`02_agent/03_build_agent`, and the IFC Intelligence page of the app) was asked to recommend two clients to continue with and two to reduce or review.
-- MAGIC 2. It called the governed ranking functions `rank_clients_for_review` and `rank_clients_to_back`, then pulled each client's profile and projects.
-- MAGIC 3. Code checked every figure in its answer against the tool output and flagged the answer for human review.
-- MAGIC 4. The team reviewed the evidence and added the judgement in this document: review versus reduce, and the actions asked of the Board.
-- MAGIC
-- MAGIC **Ranking rules**
-- MAGIC
-- MAGIC | List | Rule |
-- MAGIC |---|---|
-- MAGIC | Reduce or review | Clients with Active Past Due projects, ranked by Past Due disbursed, then Watchlist disbursed, then highest risk rating |
-- MAGIC | Continue | At least 5 Active projects, none Past Due or on the Watchlist. Ranked by lowest maximum risk rating, then Active disbursed. 11 clients qualify. |
-- MAGIC
-- MAGIC **Assumptions**
-- MAGIC
-- MAGIC - Exposure is measured on Active projects, because those are the investments IFC can still act on.
-- MAGIC - Undisbursed capital is a proxy: approved minus disbursed on Active, signed projects. It is not a legal commitment figure.
-- MAGIC - Expected credit loss is 60% of Past Due disbursed, as set by the Board.
-- MAGIC - Pending amounts are proposals, not approved commitments.
-- MAGIC - The minimum of 5 Active projects keeps one-project clients out of the "continue" list.
-- MAGIC
-- MAGIC **Limitations**
-- MAGIC
-- MAGIC - The data is a snapshot at 2026-06-30. It shows status, not trend.
-- MAGIC - Internal risk ratings and performance statuses are taken as recorded.
-- MAGIC - The ranking rules are simple and transparent by design. A different rule, such as weighting by share of exposure, could change the order below the top two.
-- MAGIC - External research came from a public news search and is limited.
-- MAGIC
-- MAGIC **Needs human review: Yes.** These are recommendations on client relationships, and both clients to continue with have one data-quality flagged project.

-- COMMAND ----------

-- Totals quoted in the exposure table
SELECT 'Reduce or review' AS grp, ROUND(SUM(active_approved_musd), 1) AS active_approved_musd,
       ROUND(SUM(active_disbursed_musd), 1) AS active_disbursed_musd,
       ROUND(SUM(active_undisbursed_proxy_musd), 1) AS undisbursed_proxy_musd,
       ROUND(SUM(pending_proposed_musd), 1) AS pending_proposed_musd,
       ROUND(SUM(past_due_disbursed_musd), 1) AS past_due_disbursed_musd,
       ROUND(SUM(case_ecl_musd), 1) AS case_ecl_musd
FROM workspace.ifc_agent.rank_clients_for_review(2)
UNION ALL
SELECT 'Continue', ROUND(SUM(active_approved_musd), 1), ROUND(SUM(active_disbursed_musd), 1),
       ROUND(SUM(active_undisbursed_proxy_musd), 1), ROUND(SUM(pending_proposed_musd), 1),
       ROUND(SUM(past_due_disbursed_musd), 1), ROUND(SUM(case_ecl_musd), 1)
FROM workspace.ifc_agent.rank_clients_to_back(2)