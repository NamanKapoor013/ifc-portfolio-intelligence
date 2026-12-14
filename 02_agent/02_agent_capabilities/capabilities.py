# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE SCHEMA IF NOT EXISTS workspace.ifc_agent;
# MAGIC
# MAGIC -- One row per client: exposure, risk, performance
# MAGIC CREATE OR REPLACE TABLE workspace.ifc_gold.client_summary AS
# MAGIC SELECT client_id, client_name,
# MAGIC   mode(industry)            AS primary_industry,
# MAGIC   COUNT(DISTINCT industry)  AS n_industries,
# MAGIC   COUNT(*)                                   AS n_projects,
# MAGIC   COUNT_IF(status = 'Active')                AS n_active,
# MAGIC   COUNT_IF(status = 'Pending')               AS n_pending,
# MAGIC   ROUND(SUM(total_approved_musd), 1)         AS approved_musd,
# MAGIC   ROUND(SUM(COALESCE(disbursed_musd, 0)), 1) AS disbursed_musd,
# MAGIC   ROUND(SUM(CASE WHEN status = 'Active' THEN COALESCE(disbursed_musd, 0) ELSE 0 END), 1) AS active_disbursed_musd,
# MAGIC   ROUND(SUM(CASE WHEN status = 'Active'
# MAGIC             THEN GREATEST(total_approved_musd - COALESCE(disbursed_musd, 0), 0) ELSE 0 END), 1) AS undisbursed_musd,
# MAGIC   ROUND(AVG(internal_risk_rating), 2)        AS avg_risk_rating,
# MAGIC   COUNT_IF(performance_status = 'Performing')       AS n_performing,
# MAGIC   COUNT_IF(performance_status = 'Watchlist')        AS n_watchlist,
# MAGIC   COUNT_IF(performance_status = 'Past Due')         AS n_past_due,
# MAGIC   COUNT_IF(performance_status = 'Exited at a loss') AS n_exited_loss,
# MAGIC   ROUND(SUM(CASE WHEN performance_status = 'Watchlist' THEN disbursed_musd ELSE 0 END), 1) AS watchlist_disbursed_musd,
# MAGIC   ROUND(SUM(CASE WHEN performance_status = 'Past Due'  THEN disbursed_musd ELSE 0 END), 1) AS past_due_disbursed_musd,
# MAGIC   ROUND(0.6 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END), 1) AS ecl_musd,
# MAGIC   COUNT_IF(performance_status IN ('Past Due', 'Watchlist')) AS n_problem_projects,
# MAGIC   ROUND(100 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END)
# MAGIC         / NULLIF(SUM(COALESCE(disbursed_musd, 0)), 0), 1)    AS past_due_pct_of_disbursed,
# MAGIC   ROUND(60 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END)
# MAGIC         / NULLIF(SUM(COALESCE(disbursed_musd, 0)), 0), 1)    AS ecl_pct_of_disbursed,
# MAGIC   MAX(days_since_last_review)                AS max_days_since_review,
# MAGIC   COUNT_IF(dq_signed_before_approval OR dq_total_mismatch OR dq_unexpected_region) AS n_dq_flagged_projects
# MAGIC FROM workspace.ifc_gold.portfolio_integrated
# MAGIC WHERE has_monitoring_record
# MAGIC GROUP BY client_id, client_name;
# MAGIC
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.get_client_profile(client STRING)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Exposure, risk and performance summary for one client (name, partial name or client ID). USD millions.'
# MAGIC RETURN SELECT * FROM workspace.ifc_gold.client_summary
# MAGIC        WHERE client_id = client OR lower(client_name) LIKE concat('%', lower(client), '%');
# MAGIC
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.rank_clients_for_review(top_n INT)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Clients of most concern, ranked by expected credit loss then Watchlist exposure.'
# MAGIC RETURN SELECT * EXCEPT (rn) FROM (
# MAGIC          SELECT *, ROW_NUMBER() OVER (ORDER BY ecl_musd DESC, watchlist_disbursed_musd DESC) AS rn
# MAGIC          FROM workspace.ifc_gold.client_summary) WHERE rn <= top_n;
# MAGIC
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.rank_clients_to_back(top_n INT)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Strongest clients: at least 3 active projects, no Past Due, Watchlist or loss exits; ranked by lowest risk rating then active exposure.'
# MAGIC RETURN SELECT * EXCEPT (rn) FROM (
# MAGIC          SELECT *, ROW_NUMBER() OVER (ORDER BY avg_risk_rating, active_disbursed_musd DESC) AS rn
# MAGIC          FROM workspace.ifc_gold.client_summary
# MAGIC          WHERE n_active >= 3 AND n_past_due = 0 AND n_watchlist = 0 AND n_exited_loss = 0) WHERE rn <= top_n;
# MAGIC
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.get_client_projects(client STRING)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Project-level evidence for one client.'
# MAGIC RETURN SELECT project_name, country, industry, product_line, status, performance_status,
# MAGIC               internal_risk_rating, environmental_category, total_approved_musd, disbursed_musd,
# MAGIC               days_since_last_review
# MAGIC        FROM workspace.ifc_gold.portfolio_integrated
# MAGIC        WHERE client_id = client OR lower(client_name) LIKE concat('%', lower(client), '%');
# MAGIC
# MAGIC SELECT client_name, ecl_musd, n_past_due FROM workspace.ifc_agent.rank_clients_for_review(3);

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.get_industry_summary()
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Portfolio performance by industry on ACTIVE projects (current exposure). USD millions.'
# MAGIC RETURN SELECT industry,
# MAGIC   COUNT(*)                                      AS n_active_projects,
# MAGIC   ROUND(SUM(total_approved_musd), 1)            AS active_approved_musd,
# MAGIC   ROUND(SUM(disbursed_musd), 1)                 AS active_disbursed_musd,
# MAGIC   ROUND(SUM(GREATEST(total_approved_musd - COALESCE(disbursed_musd, 0), 0)), 1) AS undisbursed_musd,
# MAGIC   ROUND(SUM(CASE WHEN performance_status = 'Watchlist' THEN disbursed_musd ELSE 0 END), 1) AS watchlist_disbursed_musd,
# MAGIC   ROUND(SUM(CASE WHEN performance_status = 'Past Due'  THEN disbursed_musd ELSE 0 END), 1) AS past_due_disbursed_musd,
# MAGIC   ROUND(0.6 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END), 1) AS ecl_musd,
# MAGIC   ROUND(60 * SUM(CASE WHEN performance_status = 'Past Due' THEN disbursed_musd ELSE 0 END)
# MAGIC         / NULLIF(SUM(disbursed_musd), 0), 1)    AS ecl_pct_of_active_disbursed
# MAGIC FROM workspace.ifc_gold.portfolio_integrated
# MAGIC WHERE status = 'Active'
# MAGIC GROUP BY industry;
# MAGIC
# MAGIC SELECT industry, ecl_musd, ecl_pct_of_active_disbursed
# MAGIC FROM workspace.ifc_agent.get_industry_summary() ORDER BY 3 DESC;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT client_name, primary_industry, n_industries
# MAGIC FROM workspace.ifc_agent.rank_clients_for_review(2);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- =====================================================================================
# MAGIC -- Governed business logic for the IFC CFO Office solution.
# MAGIC -- One definition of every headline figure and client ranking, used by BOTH the dashboard
# MAGIC -- and the agent, so the same question always returns the same number.
# MAGIC -- Run this whole cell once in 02_agent/02_agent_capabilities/capabilities.
# MAGIC -- =====================================================================================
# MAGIC
# MAGIC -- 1. Client evidence: one row per client, on ACTIVE projects (current exposure) -----------
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.client_evidence()
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'One row per IFC client: exposure, risk and performance evidence on Active projects. USD millions.'
# MAGIC RETURN
# MAGIC WITH project_scope AS (
# MAGIC   SELECT p.*,
# MAGIC          CASE WHEN total_approved_musd IS NOT NULL AND
# MAGIC                    ABS(total_approved_musd - (COALESCE(loan_musd,0) + COALESCE(equity_musd,0) +
# MAGIC                        COALESCE(guarantee_musd,0) + COALESCE(risk_mgmt_musd,0))) > 1.0
# MAGIC               THEN TRUE ELSE FALSE END AS allocation_mismatch_over_1m,
# MAGIC          CASE WHEN status = 'Active' AND (performance_status IS NULL OR TRIM(performance_status) = ''
# MAGIC                    OR has_monitoring_record IS NULL OR has_monitoring_record = FALSE)
# MAGIC               THEN TRUE ELSE FALSE END AS missing_active_performance
# MAGIC   FROM workspace.ifc_gold.portfolio_integrated p
# MAGIC   WHERE client_id IS NOT NULL
# MAGIC ), agg AS (
# MAGIC   SELECT client_id,
# MAGIC        MAX(client_name) AS client_name,
# MAGIC        CASE WHEN COUNT(DISTINCT industry) = 1 THEN MAX(industry) ELSE 'Multiple industries' END AS industry,
# MAGIC        CASE WHEN COUNT(DISTINCT CASE WHEN status = 'Active' THEN region END) = 1
# MAGIC             THEN MAX(CASE WHEN status = 'Active' THEN region END)
# MAGIC             WHEN COUNT(DISTINCT CASE WHEN status = 'Active' THEN region END) > 1 THEN 'Multiple regions'
# MAGIC             ELSE 'No active projects' END AS region,
# MAGIC        COUNT(*) AS n_projects,
# MAGIC        COUNT_IF(status = 'Active')  AS n_active_projects,
# MAGIC        COUNT_IF(status = 'Pending') AS n_pending_projects,
# MAGIC        COUNT_IF(status = 'Closed')  AS n_closed_projects,
# MAGIC        COUNT_IF(performance_status = 'Exited at a loss') AS n_exited_at_loss,
# MAGIC        COUNT_IF(status = 'Active' AND performance_status = 'Past Due')  AS n_active_past_due,
# MAGIC        COUNT_IF(status = 'Active' AND performance_status = 'Watchlist') AS n_active_watchlist,
# MAGIC        COUNT_IF(missing_active_performance) AS n_missing_active_performance,
# MAGIC        COUNT_IF(status = 'Active' AND disbursed_musd IS NULL) AS n_missing_active_disbursed,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating IS NULL) AS n_missing_active_ratings,
# MAGIC        MAX(CASE WHEN status = 'Active' THEN internal_risk_rating END) AS max_active_risk_rating,
# MAGIC        ROUND(AVG(CASE WHEN status = 'Active' THEN internal_risk_rating END), 2) AS avg_active_risk_rating,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 1) AS rating_1_projects,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 2) AS rating_2_projects,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 3) AS rating_3_projects,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 4) AS rating_4_projects,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 5) AS rating_5_projects,
# MAGIC        COUNT_IF(status = 'Active' AND internal_risk_rating = 6) AS rating_6_projects,
# MAGIC        ROUND(SUM(CASE WHEN status = 'Active'  THEN total_approved_musd END), 1) AS active_approved_musd,
# MAGIC        ROUND(SUM(CASE WHEN status = 'Active'  THEN disbursed_musd END), 1)      AS active_disbursed_musd,
# MAGIC        ROUND(SUM(CASE WHEN status = 'Pending' THEN total_approved_musd END), 1) AS pending_proposed_musd,
# MAGIC        ROUND(SUM(CASE WHEN status = 'Active' AND signed_date IS NOT NULL
# MAGIC                        AND total_approved_musd IS NOT NULL AND disbursed_musd IS NOT NULL
# MAGIC                        AND total_approved_musd >= disbursed_musd
# MAGIC                        AND allocation_mismatch_over_1m = FALSE
# MAGIC                       THEN total_approved_musd - disbursed_musd END), 1) AS active_undisbursed_proxy_musd,
# MAGIC        ROUND(COALESCE(SUM(CASE WHEN status = 'Active' AND performance_status = 'Past Due'
# MAGIC                       THEN disbursed_musd END), 0), 1) AS past_due_disbursed_musd,
# MAGIC        ROUND(COALESCE(SUM(CASE WHEN status = 'Active' AND performance_status = 'Watchlist'
# MAGIC                       THEN disbursed_musd END), 0), 1) AS watchlist_disbursed_musd,
# MAGIC        ROUND(0.60 * COALESCE(SUM(CASE WHEN status = 'Active' AND performance_status = 'Past Due'
# MAGIC                       THEN disbursed_musd END), 0), 1) AS case_ecl_musd,
# MAGIC        ROUND(60 * COALESCE(SUM(CASE WHEN status = 'Active' AND performance_status = 'Past Due'
# MAGIC                       THEN disbursed_musd END), 0)
# MAGIC              / NULLIF(SUM(CASE WHEN status = 'Active' THEN disbursed_musd END), 0), 1) AS case_ecl_pct_of_active_disbursed,
# MAGIC        COUNT_IF(status = 'Active' AND (dq_total_mismatch OR dq_signed_before_approval
# MAGIC                 OR dq_unexpected_region OR dq_missing_country_code)) AS n_dq_flagged_projects,
# MAGIC        MAX(CASE WHEN status = 'Active' THEN days_since_last_review END) AS max_days_since_review,
# MAGIC        CONCAT_WS(', ', SORT_ARRAY(COLLECT_SET(CASE WHEN status = 'Active' THEN project_url END)))
# MAGIC            AS evidence_project_urls
# MAGIC   FROM project_scope
# MAGIC   GROUP BY client_id
# MAGIC )
# MAGIC SELECT *,
# MAGIC        CASE WHEN n_active_past_due > 0 THEN 0 WHEN n_active_watchlist > 0 THEN 1 ELSE 2 END AS review_bucket,
# MAGIC        CASE WHEN n_active_past_due > 0 THEN 'Past Due'
# MAGIC             WHEN n_active_watchlist > 0 THEN 'Watchlist'
# MAGIC             WHEN n_active_projects = 0 THEN 'No active projects'
# MAGIC             WHEN n_missing_active_performance > 0 THEN 'Unknown'
# MAGIC             ELSE 'No Active distress' END AS performance_status
# MAGIC FROM agg;
# MAGIC
# MAGIC -- 2. Client profile (one client) ---------------------------------------------------------
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.get_client_profile(client STRING)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Exposure, risk and performance evidence for one client (client ID, or full or partial name). USD millions.'
# MAGIC RETURN SELECT * FROM workspace.ifc_agent.client_evidence()
# MAGIC        WHERE client_id = client OR lower(client_name) LIKE concat('%', lower(client), '%');
# MAGIC
# MAGIC -- 3. Clients to reduce or place under review ---------------------------------------------
# MAGIC -- Rule: clients with Active Past Due projects first, then Watchlist; within each, by Past Due
# MAGIC -- disbursed, then Watchlist disbursed, then highest risk rating, then active disbursed.
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.rank_clients_for_review(top_n INT)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Clients of most concern: Active Past Due exposure first, then Watchlist exposure, then risk rating.'
# MAGIC RETURN SELECT * FROM (
# MAGIC          SELECT *, ROW_NUMBER() OVER (
# MAGIC                      ORDER BY review_bucket ASC,
# MAGIC                               past_due_disbursed_musd DESC NULLS LAST,
# MAGIC                               watchlist_disbursed_musd DESC NULLS LAST,
# MAGIC                               max_active_risk_rating DESC NULLS LAST,
# MAGIC                               active_disbursed_musd DESC NULLS LAST,
# MAGIC                               client_id ASC) AS priority_rank
# MAGIC          FROM workspace.ifc_agent.client_evidence()
# MAGIC          WHERE n_active_projects > 0 AND review_bucket < 2)
# MAGIC        WHERE priority_rank <= top_n;
# MAGIC
# MAGIC -- 4. Clients to continue investing in ----------------------------------------------------
# MAGIC -- Rule: at least 5 Active projects (a material relationship), no Active Past Due or Watchlist
# MAGIC -- projects, complete performance data; ranked by lowest maximum risk rating, then active disbursed.
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.rank_clients_to_back(top_n INT)
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'Strongest client relationships: 5+ Active projects, no Past Due or Watchlist, lowest maximum risk rating, then largest active exposure.'
# MAGIC RETURN SELECT * FROM (
# MAGIC          SELECT *, ROW_NUMBER() OVER (
# MAGIC                      ORDER BY max_active_risk_rating ASC,
# MAGIC                               active_disbursed_musd DESC NULLS LAST,
# MAGIC                               client_id ASC) AS priority_rank
# MAGIC          FROM workspace.ifc_agent.client_evidence()
# MAGIC          WHERE n_active_projects >= 5
# MAGIC            AND n_active_past_due = 0 AND n_active_watchlist = 0
# MAGIC            AND n_missing_active_performance = 0
# MAGIC            AND max_active_risk_rating IS NOT NULL)
# MAGIC        WHERE priority_rank <= top_n;
# MAGIC
# MAGIC -- 5. Headline portfolio KPIs -------------------------------------------------------------
# MAGIC CREATE OR REPLACE FUNCTION workspace.ifc_agent.get_portfolio_kpis()
# MAGIC RETURNS TABLE
# MAGIC COMMENT 'The four headline CFO Office KPIs with their populations, methods and data-quality notes. USD millions.'
# MAGIC RETURN
# MAGIC WITH s AS (
# MAGIC   SELECT p.*,
# MAGIC          CASE WHEN total_approved_musd IS NOT NULL AND
# MAGIC                    ABS(total_approved_musd - (COALESCE(loan_musd,0) + COALESCE(equity_musd,0) +
# MAGIC                        COALESCE(guarantee_musd,0) + COALESCE(risk_mgmt_musd,0))) > 1.0
# MAGIC               THEN TRUE ELSE FALSE END AS allocation_mismatch_over_1m
# MAGIC   FROM workspace.ifc_gold.portfolio_integrated p
# MAGIC ), t AS (
# MAGIC   SELECT
# MAGIC     MAX(as_of_date) AS latest_date,
# MAGIC     COUNT_IF(as_of_date < (SELECT MAX(as_of_date) FROM s)) AS stale_record_count,
# MAGIC     COUNT_IF(status = 'Active' AND disbursed_musd IS NULL) AS missing_active_disbursed_count,
# MAGIC     COUNT_IF(status = 'Active' AND signed_date IS NULL)    AS active_unsigned_count,
# MAGIC     COUNT_IF(status = 'Active' AND allocation_mismatch_over_1m) AS active_allocation_mismatch_count,
# MAGIC     COUNT_IF(status = 'Active' AND performance_status = 'Past Due')  AS past_due_count,
# MAGIC     COUNT_IF(status = 'Active' AND performance_status = 'Watchlist') AS watchlist_count,
# MAGIC     ROUND(SUM(CASE WHEN status = 'Active' AND performance_status = 'Past Due'  THEN disbursed_musd END), 1) AS past_due_musd,
# MAGIC     ROUND(SUM(CASE WHEN status = 'Active' AND performance_status = 'Watchlist' THEN disbursed_musd END), 1) AS watchlist_musd
# MAGIC   FROM s
# MAGIC ), k AS (
# MAGIC   SELECT 1 AS display_order, 'board_approved_investment' AS metric_id,
# MAGIC          ROUND(SUM(CASE WHEN status IN ('Active','Closed') AND approval_date IS NOT NULL
# MAGIC                         THEN total_approved_musd END), 1) AS value_musd,
# MAGIC          'Active and Closed projects with a Board approval date' AS population,
# MAGIC          'Sum of total_approved_musd. Pending (proposed) and Dropped projects are excluded.' AS method
# MAGIC   FROM s
# MAGIC   UNION ALL
# MAGIC   SELECT 2, 'disbursed_capital',
# MAGIC          ROUND(SUM(CASE WHEN status = 'Active' THEN disbursed_musd END), 1),
# MAGIC          'Active projects',
# MAGIC          'Sum of disbursed_musd on Active projects (capital currently deployed).'
# MAGIC   FROM s
# MAGIC   UNION ALL
# MAGIC   SELECT 3, 'undisbursed_capital_proxy',
# MAGIC          ROUND(SUM(CASE WHEN status = 'Active' AND signed_date IS NOT NULL
# MAGIC                          AND total_approved_musd IS NOT NULL AND disbursed_musd IS NOT NULL
# MAGIC                          AND total_approved_musd >= disbursed_musd
# MAGIC                          AND allocation_mismatch_over_1m = FALSE
# MAGIC                         THEN total_approved_musd - disbursed_musd END), 1),
# MAGIC          'Active, signed projects',
# MAGIC          'Sum of approved minus disbursed. A proxy for undisbursed commitments: projects whose approved total differs from their product amounts by more than USD 1M are excluded.'
# MAGIC   FROM s
# MAGIC   UNION ALL
# MAGIC   SELECT 4, 'capital_requiring_attention',
# MAGIC          ROUND(SUM(CASE WHEN status = 'Active' AND performance_status IN ('Past Due','Watchlist')
# MAGIC                         THEN disbursed_musd END), 1),
# MAGIC          'Active projects that are Past Due or on the Watchlist',
# MAGIC          'Sum of disbursed_musd. Expected credit loss is reported separately as 60% of the Past Due part.'
# MAGIC   FROM s
# MAGIC )
# MAGIC SELECT k.metric_id, k.value_musd, 'USD millions' AS unit, t.latest_date AS as_of_date,
# MAGIC        k.population, k.method,
# MAGIC        'workspace.ifc_gold.portfolio_integrated' AS source,
# MAGIC        CONCAT('records_older_than_latest_as_of_date=', t.stale_record_count,
# MAGIC               '; active_missing_disbursed=', t.missing_active_disbursed_count,
# MAGIC               '; active_unsigned=', t.active_unsigned_count,
# MAGIC               '; active_allocation_mismatch_over_1m=', t.active_allocation_mismatch_count,
# MAGIC               '; past_due_projects=', t.past_due_count, ' (', t.past_due_musd, ' USD M)',
# MAGIC               '; watchlist_projects=', t.watchlist_count, ' (', t.watchlist_musd, ' USD M)') AS quality_flags,
# MAGIC        'Case-specific definitions agreed by the project team; see README assumptions.' AS limitations,
# MAGIC        k.display_order
# MAGIC FROM k CROSS JOIN t;
# MAGIC
# MAGIC -- 6. Checks ------------------------------------------------------------------------------
# MAGIC SELECT metric_id, value_musd FROM workspace.ifc_agent.get_portfolio_kpis() ORDER BY display_order;
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC GRANT MODIFY ON SCHEMA workspace.ifc_agent TO `REPLACE_WITH_APP_PRINCIPAL_ID`;

# COMMAND ----------

# MAGIC %sql
# MAGIC GRANT USE CATALOG ON CATALOG workspace TO `account users`;
# MAGIC GRANT USE SCHEMA, SELECT, EXECUTE, MODIFY ON SCHEMA workspace.ifc_agent TO `account users`;
# MAGIC GRANT USE SCHEMA, SELECT ON SCHEMA workspace.ifc_gold TO `account users`;