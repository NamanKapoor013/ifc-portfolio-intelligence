-- Databricks notebook source
DESCRIBE TABLE workspace.ifc_clean.projects_raw;

-- COMMAND ----------

DESCRIBE TABLE workspace.ifc_clean.projects_raw;

-- COMMAND ----------

DESCRIBE TABLE workspace.ifc_clean.monitoring_raw;

-- COMMAND ----------

SELECT *
FROM workspace.ifc_clean.projects_raw
LIMIT 5;

-- COMMAND ----------

SELECT *
FROM workspace.ifc_clean.monitoring_raw
LIMIT 5;

-- COMMAND ----------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT project_number) AS unique_projects
FROM workspace.ifc_clean.projects_raw;

-- COMMAND ----------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT project_number) AS unique_projects
FROM workspace.ifc_clean.monitoring_raw;

-- COMMAND ----------

SELECT
    project_number,
    COUNT(*) AS number_of_records,
    COUNT(DISTINCT document_type) AS different_document_types
FROM workspace.ifc_clean.projects_raw
WHERE project_number IS NOT NULL
GROUP BY project_number
HAVING COUNT(*) > 1
ORDER BY number_of_records DESC
LIMIT 20;

-- COMMAND ----------

SELECT
    project_number,
    COUNT(*) AS number_of_records,
    COUNT(DISTINCT client_id) AS different_clients,
    COUNT(DISTINCT performance_status) AS different_statuses
FROM workspace.ifc_clean.monitoring_raw
WHERE project_number IS NOT NULL
GROUP BY project_number
HAVING COUNT(*) > 1
ORDER BY number_of_records DESC
LIMIT 20;

-- COMMAND ----------

SHOW TABLES IN workspace.ifc_clean;

-- COMMAND ----------

DESCRIBE TABLE workspace.ifc_clean.projects;

-- COMMAND ----------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT project_number) AS unique_projects
FROM workspace.ifc_clean.projects;

-- COMMAND ----------

SELECT
    project_number,
    client_id,
    client_name,
    disbursed_musd,
    performance_status,
    internal_risk_rating
FROM workspace.ifc_clean.monitoring_raw
WHERE project_number = '9198';

-- COMMAND ----------

SELECT
    'Projects' AS source,
    project_number,
    project_url,
    project_name AS record_name,
    document_type AS record_type

FROM workspace.ifc_clean.projects

WHERE project_number = '9198'

UNION ALL

SELECT
    'Monitoring' AS source,
    project_number,
    project_url,
    client_name AS record_name,
    performance_status AS record_type

FROM workspace.ifc_clean.monitoring_raw

WHERE project_number = '9198';

-- COMMAND ----------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT project_url) AS unique_urls

FROM workspace.ifc_clean.projects;

-- COMMAND ----------

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT project_url) AS unique_urls

FROM workspace.ifc_clean.monitoring_raw;

-- COMMAND ----------

SELECT
    COUNT(*) AS project_records,

    COUNT(m.project_url) AS matched_records,

    COUNT(*) - COUNT(m.project_url) AS unmatched_records

FROM workspace.ifc_clean.projects p

LEFT JOIN workspace.ifc_clean.monitoring_raw m

ON p.project_url = m.project_url;

-- COMMAND ----------

CREATE OR REPLACE TABLE
workspace.ifc_clean.combined_portfolio_ws2 AS

SELECT
    p.*,

    m.client_id,
    m.client_name,
    TRY_CAST(m.internal_risk_rating AS INT)
        AS internal_risk_rating,
    m.currency,
    TRY_CAST(m.disbursed_musd AS DOUBLE)
        AS disbursed_musd,
    m.performance_status,
    TRY_CAST(m.days_since_last_review AS INT)
        AS days_since_last_review

FROM workspace.ifc_clean.projects p

LEFT JOIN workspace.ifc_clean.monitoring_raw m

    ON p.project_url = m.project_url;

-- COMMAND ----------

SELECT
    COUNT(*) AS total_records,

    COUNT(DISTINCT project_url) AS unique_projects,

    COUNT(client_id) AS records_with_monitoring

FROM workspace.ifc_clean.combined_portfolio_ws2;

-- COMMAND ----------

SHOW COLUMNS IN workspace.ifc_clean.projects;

-- COMMAND ----------

DESCRIBE TABLE workspace.ifc_clean.combined_portfolio_ws2;

-- COMMAND ----------

SELECT
    environmental_category,
    performance_status,
    COUNT(*) AS number_of_records

FROM workspace.ifc_clean.combined_portfolio_ws2

GROUP BY
    environmental_category,
    performance_status

ORDER BY
    environmental_category,
    performance_status;

-- COMMAND ----------

SELECT
    environmental_category,
    performance_status,
    COUNT(*) AS number_of_records

FROM workspace.ifc_clean.combined_portfolio_ws2

GROUP BY
    environmental_category,
    performance_status

ORDER BY
    environmental_category,
    performance_status;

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

SELECT

    COUNT(*) AS total_projects,

    SUM(total_approved_musd)
        AS total_approved_musd,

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

SELECT
    performance_status,

    COUNT(*) AS total_projects,

    COUNT(disbursed_musd) AS projects_with_disbursements,

    COUNT(*) - COUNT(disbursed_musd)
        AS missing_disbursements,

    SUM(disbursed_musd) AS total_disbursed_musd

FROM workspace.ifc_clean.combined_portfolio_ws2

WHERE environmental_category = 'A'

AND performance_status IN ('Past Due', 'Watchlist')

GROUP BY performance_status;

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