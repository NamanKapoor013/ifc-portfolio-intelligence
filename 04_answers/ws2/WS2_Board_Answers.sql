-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Workstream 2: Integrated Portfolio View
-- MAGIC
-- MAGIC ## Objective
-- MAGIC Combine IFC's Project Portfolio and Project Monitoring datasets to identify financially distressed Category A projects and quantify the associated financial exposure.
-- MAGIC
-- MAGIC ## Data sources
-- MAGIC - Project Portfolio: workspace.ifc_clean.projects
-- MAGIC - Project Monitoring: workspace.ifc_clean.monitoring_raw
-- MAGIC
-- MAGIC ## Methodology
-- MAGIC The datasets were matched using project_url, which was verified as unique within both datasets.
-- MAGIC
-- MAGIC A LEFT JOIN was used to preserve all 5,000 project records, including projects without monitoring records.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC %md
-- MAGIC ## Board Question 1
-- MAGIC
-- MAGIC Which Category A projects are currently Past Due or on the Watchlist, who are the clients, and how much was approved for each?
-- MAGIC
-- MAGIC The following query identifies these projects and ranks them by approved investment.

-- COMMAND ----------

SELECT
    project_url,
    project_number,
    project_name,
    country,
    client_name,
    environmental_category,
    performance_status,
    internal_risk_rating,
    total_approved_musd,
    disbursed_musd

FROM workspace.ifc_clean.combined_portfolio_ws2

WHERE environmental_category = 'A'

AND performance_status IN ('Past Due', 'Watchlist')

ORDER BY total_approved_musd DESC;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC %md
-- MAGIC ## Board Question 2
-- MAGIC
-- MAGIC How much of IFC's disbursed capital is tied up in these projects, and how much should IFC set aside to cover potential losses?
-- MAGIC
-- MAGIC The case specifies a simplified expected credit loss assumption:
-- MAGIC - Past Due projects: 60% of disbursed amounts are assumed lost.
-- MAGIC - Watchlist projects: included in total exposure, but no loss assumption is applied.

-- COMMAND ----------

SELECT

    COUNT(*) AS total_projects,

    SUM(disbursed_musd)
        AS total_disbursed_exposure_musd,

    SUM(
        CASE
            WHEN performance_status = 'Past Due'
            THEN disbursed_musd
            ELSE 0
        END
    ) AS past_due_disbursed_musd,

    SUM(
        CASE
            WHEN performance_status = 'Watchlist'
            THEN disbursed_musd
            ELSE 0
        END
    ) AS watchlist_disbursed_musd,

    SUM(
        CASE
            WHEN performance_status = 'Past Due'
            THEN disbursed_musd * 0.60
            ELSE 0
        END
    ) AS expected_credit_loss_musd

FROM workspace.ifc_clean.combined_portfolio_ws2

WHERE environmental_category = 'A'

AND performance_status IN ('Past Due', 'Watchlist');

-- COMMAND ----------

-- MAGIC %md
-- MAGIC %md
-- MAGIC ## Additional Analysis: Client-Level Risk Exposure
-- MAGIC
-- MAGIC This analysis groups distressed Category A projects by client to identify where financial exposure and expected credit losses are concentrated.

-- COMMAND ----------

SELECT
    client_id,
    client_name,

    COUNT(*) AS total_projects,

    SUM(
        CASE WHEN performance_status = 'Past Due'
        THEN 1 ELSE 0 END
    ) AS past_due_projects,

    SUM(
        CASE WHEN performance_status = 'Watchlist'
        THEN 1 ELSE 0 END
    ) AS watchlist_projects,

    SUM(disbursed_musd) AS total_disbursed_exposure,

    SUM(
        CASE
            WHEN performance_status = 'Past Due'
            THEN disbursed_musd * 0.60
            ELSE 0
        END
    ) AS expected_credit_loss,

    SUM(total_approved_musd) AS total_approved

FROM workspace.ifc_clean.combined_portfolio_ws2

WHERE environmental_category = 'A'

AND performance_status IN ('Past Due', 'Watchlist')

GROUP BY client_id, client_name

ORDER BY expected_credit_loss DESC;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC %md
-- MAGIC ## Executive Summary
-- MAGIC
-- MAGIC The analysis identified 95 Category A projects requiring attention, consisting of 35 Past Due projects and 60 Watchlist projects.
-- MAGIC
-- MAGIC These projects represent approximately USD 11.45 billion in disbursed exposure.
-- MAGIC
-- MAGIC Applying the case's simplified expected credit loss assumption of 60% to Past Due project disbursements produces an expected loss reserve of approximately USD 3.31 billion.
-- MAGIC
-- MAGIC A client-level analysis was also conducted to identify where financial exposure and potential losses are concentrated.
-- MAGIC
-- MAGIC All amounts are reported in USD millions unless otherwise specified.