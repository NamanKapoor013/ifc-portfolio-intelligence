# Databricks notebook source
# MAGIC %md
# MAGIC Question 1: Show the total IFC loan investment by region for projects approved in the last 5 years
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT region,
# MAGIC        ROUND(SUM(loan_musd), 1) AS loan_investment_musd,
# MAGIC        COUNT(*) AS projects
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE approval_date >= DATE'2021-07-01'
# MAGIC GROUP BY region
# MAGIC ORDER BY loan_investment_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 2: List the top 10 projects by Total IFC investment as approved by the Board.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC     project_number,
# MAGIC     project_name,
# MAGIC     country,
# MAGIC     region,
# MAGIC     product_line,
# MAGIC     status,
# MAGIC     approval_date,
# MAGIC     ROUND(total_approved_musd, 1) AS total_approved_musd
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE approval_date IS NOT NULL
# MAGIC ORDER BY total_approved_musd DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC Question 3: Compare Equity vs Loan investment across industries, excluding Dropped projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT industry,
# MAGIC        ROUND(SUM(equity_musd), 1) AS equity_musd,
# MAGIC        ROUND(SUM(loan_musd), 1) AS loan_musd,
# MAGIC        ROUND(SUM(equity_musd) + SUM(loan_musd), 1) AS total_musd,
# MAGIC        ROUND(100.0 * SUM(equity_musd) / NULLIF(SUM(equity_musd) + SUM(loan_musd), 0), 1) AS equity_share_pct,
# MAGIC        ROUND(100.0 * SUM(loan_musd) / NULLIF(SUM(equity_musd) + SUM(loan_musd), 0), 1) AS loan_share_pct,
# MAGIC        COUNT_IF(equity_musd > 0) AS projects_with_equity,
# MAGIC        COUNT_IF(loan_musd > 0) AS projects_with_loan
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status <> 'Dropped'
# MAGIC GROUP BY industry
# MAGIC ORDER BY total_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 4: Which countries received more than $1,000M of IFC loan investment across their Active and Closed projects?

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC     country,
# MAGIC     region,
# MAGIC     ROUND(SUM(loan_musd), 1) AS total_loan_musd,
# MAGIC     COUNT(DISTINCT project_url) AS project_count
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status IN ('Active', 'Closed')
# MAGIC   AND loan_musd > 0
# MAGIC GROUP BY country, region
# MAGIC HAVING SUM(loan_musd) > 1000
# MAGIC ORDER BY total_loan_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 5: Show the trend of IFC approved investment year-over-year.

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH yearly AS (
# MAGIC   SELECT YEAR(approval_date) AS approval_year,
# MAGIC          SUM(total_approved_musd) AS approved_raw,
# MAGIC          SUM(CASE WHEN status = 'Dropped' THEN total_approved_musd ELSE 0 END) AS dropped_raw,
# MAGIC          COUNT(*) AS projects
# MAGIC   FROM `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE approval_date IS NOT NULL
# MAGIC   GROUP BY YEAR(approval_date)
# MAGIC ),
# MAGIC flagged AS (
# MAGIC   SELECT *,
# MAGIC          CASE WHEN approval_year = MIN(approval_year) OVER () OR approval_year = 2026
# MAGIC               THEN 'Partial year' ELSE 'Full year' END AS year_coverage,
# MAGIC          LAG(approved_raw) OVER (ORDER BY approval_year) AS prev_raw,
# MAGIC          LAG(approval_year) OVER (ORDER BY approval_year) AS prev_year,
# MAGIC          MIN(approval_year) OVER () AS first_year
# MAGIC   FROM yearly
# MAGIC )
# MAGIC SELECT approval_year,
# MAGIC        ROUND(approved_raw, 1) AS total_approved_musd,
# MAGIC        projects,
# MAGIC        ROUND(dropped_raw, 1) AS dropped_musd,
# MAGIC        CASE WHEN year_coverage = 'Full year' AND prev_year <> first_year
# MAGIC             THEN ROUND(100.0 * (approved_raw - prev_raw) / prev_raw, 1) END AS yoy_change_pct,
# MAGIC        year_coverage
# MAGIC FROM flagged
# MAGIC ORDER BY approval_year

# COMMAND ----------

# MAGIC %md
# MAGIC Question 6: What are the top performing regions by committed investment? Treat a project as committed once its agreements are signed, unless it was later Dropped.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC     region,
# MAGIC     ROUND(SUM(total_approved_musd), 1) AS committed_investment_musd,
# MAGIC     COUNT(DISTINCT project_url) AS committed_projects,
# MAGIC     ROUND(AVG(total_approved_musd), 1) AS avg_project_size_musd
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE signed_date IS NOT NULL 
# MAGIC   AND status <> 'Dropped'
# MAGIC GROUP BY region
# MAGIC ORDER BY committed_investment_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 7: List the 10 countries with the highest number of Active projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC     country,
# MAGIC     region,
# MAGIC     COUNT(DISTINCT project_url) AS active_projects,
# MAGIC     ROUND(SUM(total_approved_musd), 1) AS total_approved_musd
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status = 'Active'
# MAGIC GROUP BY country, region
# MAGIC ORDER BY active_projects DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC Question 8: Show the IFC investment split (Loan / Equity / Guarantee / Risk Management) for East Asia & Pacific, excluding Dropped projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH t AS (
# MAGIC   SELECT SUM(loan_musd) AS loan,
# MAGIC          SUM(equity_musd) AS equity,
# MAGIC          SUM(guarantee_musd) AS guarantee,
# MAGIC          SUM(risk_mgmt_musd) AS risk_mgmt,
# MAGIC          SUM(loan_musd + equity_musd + guarantee_musd + risk_mgmt_musd) AS product_total,
# MAGIC          SUM(total_approved_musd) AS board_total,
# MAGIC          COUNT_IF(loan_musd > 0) AS n_loan,
# MAGIC          COUNT_IF(equity_musd > 0) AS n_equity,
# MAGIC          COUNT_IF(guarantee_musd > 0) AS n_guarantee,
# MAGIC          COUNT_IF(risk_mgmt_musd > 0) AS n_risk_mgmt,
# MAGIC          COUNT(*) AS n_projects
# MAGIC   FROM `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE region = 'East Asia & Pacific'
# MAGIC     AND status <> 'Dropped'
# MAGIC ),
# MAGIC split AS (
# MAGIC   SELECT 'Loan' AS product_type, loan AS amt, n_loan AS projects_with_product, product_total, board_total, n_projects FROM t
# MAGIC   UNION ALL SELECT 'Equity', equity, n_equity, product_total, board_total, n_projects FROM t
# MAGIC   UNION ALL SELECT 'Guarantee', guarantee, n_guarantee, product_total, board_total, n_projects FROM t
# MAGIC   UNION ALL SELECT 'Risk Management', risk_mgmt, n_risk_mgmt, product_total, board_total, n_projects FROM t
# MAGIC )
# MAGIC SELECT product_type,
# MAGIC        ROUND(amt, 1) AS investment_musd,
# MAGIC        ROUND(100.0 * amt / NULLIF(product_total, 0), 1) AS share_pct,
# MAGIC        projects_with_product,
# MAGIC        n_projects AS distinct_projects_in_region,
# MAGIC        ROUND(product_total, 1) AS product_sum_musd,
# MAGIC        ROUND(board_total, 1) AS board_approved_total_musd
# MAGIC FROM split
# MAGIC ORDER BY amt DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 9: Which 10 WB Country Codes have the longest average time between approval and signing? Only include codes with at least 10 signed projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC     wb_country_code,
# MAGIC     country,
# MAGIC     COUNT(*) AS signed_projects,
# MAGIC     ROUND(AVG(DATEDIFF(signed_date, approval_date)), 1) AS avg_approval_to_signing_days,
# MAGIC     ROUND(MIN(DATEDIFF(signed_date, approval_date)), 1) AS min_days,
# MAGIC     ROUND(MAX(DATEDIFF(signed_date, approval_date)), 1) AS max_days
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE approval_date IS NOT NULL
# MAGIC   AND signed_date IS NOT NULL
# MAGIC   AND signed_date >= approval_date
# MAGIC   AND wb_country_code IS NOT NULL
# MAGIC GROUP BY wb_country_code, country
# MAGIC HAVING COUNT(*) >= 10
# MAGIC ORDER BY avg_approval_to_signing_days DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC Question 10: For each industry, show the number of projects approved and the number first invested each year from 2020 to 2025.

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH years AS (
# MAGIC   SELECT * FROM VALUES (2020), (2021), (2022), (2023), (2024), (2025) AS y(yr)
# MAGIC ),
# MAGIC industries AS (
# MAGIC   SELECT DISTINCT industry
# MAGIC   FROM `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE industry IS NOT NULL
# MAGIC )
# MAGIC SELECT i.industry,
# MAGIC        y.yr AS year,
# MAGIC        COUNT_IF(YEAR(p.approval_date) = y.yr) AS approved_count,
# MAGIC        COUNT_IF(YEAR(p.invested_date) = y.yr) AS first_invested_count,
# MAGIC        COUNT_IF(YEAR(p.approval_date) = y.yr AND p.invested_date IS NULL) AS approved_not_yet_invested,
# MAGIC        COUNT_IF(YEAR(p.approval_date) = y.yr AND p.status = 'Dropped') AS approved_later_dropped
# MAGIC FROM industries i
# MAGIC CROSS JOIN years y
# MAGIC LEFT JOIN `workspace`.`ifc_clean`.`projects` p
# MAGIC   ON p.industry = i.industry
# MAGIC  AND (YEAR(p.approval_date) = y.yr OR YEAR(p.invested_date) = y.yr)
# MAGIC GROUP BY i.industry, y.yr
# MAGIC ORDER BY i.industry, y.yr

# COMMAND ----------

# MAGIC %md
# MAGIC
# MAGIC Question 11 : “Show the average time taken between:
# MAGIC Approval → Signing → Investment for each region.”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   region,
# MAGIC   COUNT(*) AS projects_with_complete_timeline,
# MAGIC   ROUND(AVG(DATEDIFF(signed_date, approval_date)), 1) AS avg_approval_to_signing_days,
# MAGIC   ROUND(AVG(DATEDIFF(invested_date, signed_date)), 1) AS avg_signing_to_investment_days,
# MAGIC   ROUND(AVG(DATEDIFF(invested_date, approval_date)), 1) AS avg_approval_to_investment_days
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   approval_date IS NOT NULL
# MAGIC   AND signed_date IS NOT NULL
# MAGIC   AND invested_date IS NOT NULL
# MAGIC   AND dq_signed_before_approval IS NOT TRUE
# MAGIC GROUP BY
# MAGIC   region
# MAGIC ORDER BY
# MAGIC   avg_approval_to_investment_days DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 12: “List Pending projects whose Projected Board Date has passed as of their As of Date but that have not yet been approved.”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     project_number,
# MAGIC     project_name,
# MAGIC     country,
# MAGIC     region,
# MAGIC     product_line,
# MAGIC     projected_board_date,
# MAGIC     as_of_date,
# MAGIC     DATEDIFF(as_of_date, projected_board_date) AS days_overdue,
# MAGIC     ROUND(total_approved_musd, 1) AS total_approved_musd
# MAGIC FROM workspace.ifc_clean.projects
# MAGIC WHERE status = 'Pending'
# MAGIC   AND approval_date IS NULL
# MAGIC   AND projected_board_date IS NOT NULL
# MAGIC   AND as_of_date IS NOT NULL
# MAGIC   AND projected_board_date < as_of_date
# MAGIC ORDER BY days_overdue DESC, project_number

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   `region`,
# MAGIC   COUNT(DISTINCT `project_number`) AS delayed_projects,
# MAGIC   ROUND(SUM(`total_approved_musd`), 1) AS total_proposed_musd
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   `status` = 'Pending'
# MAGIC   AND `projected_board_date` IS NOT NULL
# MAGIC   AND `as_of_date` IS NOT NULL
# MAGIC   AND `projected_board_date` < `as_of_date`
# MAGIC   AND `approval_date` IS NULL
# MAGIC GROUP BY
# MAGIC   `region`
# MAGIC ORDER BY
# MAGIC   delayed_projects DESC
# MAGIC   

# COMMAND ----------

# MAGIC %md
# MAGIC Question 13: Which Active projects have new renewable power generation as their main purpose? Show the count and approved amount by region.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   region,
# MAGIC   COUNT(*) AS project_count,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS total_approved_musd
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   status = 'Active'
# MAGIC   AND (
# MAGIC     project_description ILIKE '%solar PV%'
# MAGIC     OR project_description ILIKE '%solar plant%'
# MAGIC     OR project_description ILIKE '%wind capacity%'
# MAGIC     OR project_description ILIKE '%wind farm%'
# MAGIC     OR project_description ILIKE '%hydropower%'
# MAGIC     OR project_description ILIKE '%geothermal plant%'
# MAGIC     OR project_description ILIKE '%renewable generation%'
# MAGIC     OR (
# MAGIC       project_name ILIKE '%Renewables%'
# MAGIC       AND project_description ILIKE '%MW%'
# MAGIC     )
# MAGIC   )
# MAGIC   AND project_description NOT ILIKE '%gas-fired%'
# MAGIC   AND project_description NOT ILIKE '%thermal generation%'
# MAGIC   AND project_description NOT ILIKE '%transmission%'
# MAGIC   AND project_description NOT ILIKE '%distribution%'
# MAGIC   AND project_description NOT ILIKE '%battery storage%'
# MAGIC   AND project_description NOT ILIKE '%efficiency%'
# MAGIC GROUP BY
# MAGIC   region
# MAGIC ORDER BY
# MAGIC   total_approved_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 14: “How many Summary of Proposed Investment documents were disclosed each year after 2020?”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   region,
# MAGIC   COUNT(*) AS project_count,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS approved_musd
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   `status` = 'Pending'
# MAGIC   AND `environmental_category` = 'A'
# MAGIC GROUP BY
# MAGIC   region
# MAGIC ORDER BY
# MAGIC   approved_musd DESC
# MAGIC   

# COMMAND ----------

# MAGIC %md
# MAGIC Question 15:
# MAGIC “Which projects have an Environmental Category = A but are still Pending? Show the count and approved amount by region.”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   YEAR(`date_disclosed`) AS disclosure_year,
# MAGIC   COUNT(*) AS document_count
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   `document_type` = 'Summary of Proposed Investment'
# MAGIC   AND `date_disclosed` > DATE '2020-12-31'
# MAGIC   AND `date_disclosed` IS NOT NULL
# MAGIC GROUP BY
# MAGIC   YEAR(`date_disclosed`)
# MAGIC ORDER BY
# MAGIC   disclosure_year
# MAGIC   

# COMMAND ----------

# MAGIC %md
# MAGIC Question 16: “Find all projects with Document Type = Environmental & Social Review Summary, broken down by Environmental Category.”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   environmental_category,
# MAGIC   COUNT(*) AS project_count,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS total_approved_musd
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   document_type = 'Environmental & Social Review Summary'
# MAGIC GROUP BY
# MAGIC   environmental_category
# MAGIC ORDER BY
# MAGIC   project_count DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 17.
# MAGIC
# MAGIC “Show approved investment by Department for projects approved in the last 5 years.”

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   department,
# MAGIC   COUNT(DISTINCT project_number) AS project_count,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS approved_investment_musd
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   approval_date >= DATE '2021-07-01'
# MAGIC   AND department IS NOT NULL
# MAGIC GROUP BY
# MAGIC   department
# MAGIC ORDER BY
# MAGIC   approved_investment_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 18.
# MAGIC
# MAGIC “Compare Product Line categories (Loan, Equity, Guarantee, Risk Management) across regions, excluding Dropped projects.”
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     COALESCE(region, 'Unknown') AS region,
# MAGIC     product_line,
# MAGIC     ROUND(SUM(total_approved_musd), 1) AS approved_musd,
# MAGIC     COUNT(*) AS project_count
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status <> 'Dropped'
# MAGIC   AND product_line IN ('Loan', 'Equity', 'Guarantee', 'Risk Management')
# MAGIC GROUP BY COALESCE(region, 'Unknown'), product_line
# MAGIC ORDER BY 
# MAGIC     CASE region
# MAGIC         WHEN 'Sub-Saharan Africa' THEN 1
# MAGIC         WHEN 'Latin America & Caribbean' THEN 2
# MAGIC         WHEN 'East Asia & Pacific' THEN 3
# MAGIC         WHEN 'Europe & Central Asia' THEN 4
# MAGIC         WHEN 'South Asia' THEN 5
# MAGIC         WHEN 'Middle East & North Africa' THEN 6
# MAGIC         ELSE 7
# MAGIC     END,
# MAGIC     approved_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 19: Which industries receive the largest risk management investments, and what share of each industry's investment is risk management?

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH industry_totals AS (
# MAGIC   SELECT
# MAGIC     COALESCE(NULLIF(TRIM(industry), ''), 'Unknown') AS industry,
# MAGIC     SUM(risk_mgmt_musd) AS risk_mgmt_musd,
# MAGIC     SUM(total_approved_musd) AS total_approved_musd,
# MAGIC     COUNT(*) AS total_projects,
# MAGIC     COUNT_IF(risk_mgmt_musd > 0) AS risk_mgmt_projects
# MAGIC   FROM
# MAGIC     `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE
# MAGIC     industry IS NOT NULL
# MAGIC   GROUP BY
# MAGIC     industry
# MAGIC )
# MAGIC SELECT
# MAGIC   industry,
# MAGIC   ROUND(risk_mgmt_musd, 1) AS risk_mgmt_investment_musd,
# MAGIC   risk_mgmt_projects,
# MAGIC   ROUND(total_approved_musd, 1) AS total_industry_investment_musd,
# MAGIC   total_projects,
# MAGIC   ROUND(100.0 * risk_mgmt_musd / NULLIF(total_approved_musd, 0), 1) AS risk_mgmt_share_pct
# MAGIC FROM
# MAGIC   industry_totals
# MAGIC WHERE
# MAGIC   risk_mgmt_musd > 0
# MAGIC ORDER BY
# MAGIC   risk_mgmt_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 20: "Show the number of projects approved by each Department yearly from 2020 to 2025."

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   YEAR(`approval_date`) AS approval_year,
# MAGIC   `department`,
# MAGIC   COUNT(DISTINCT `project_number`) AS approved_projects
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   `approval_date` >= DATE '2020-01-01'
# MAGIC   AND `approval_date` < DATE '2026-01-01'
# MAGIC GROUP BY
# MAGIC   YEAR(`approval_date`),
# MAGIC   `department`
# MAGIC ORDER BY
# MAGIC   approval_year,
# MAGIC   `department`

# COMMAND ----------

# MAGIC %md
# MAGIC Question 21: Find all Dropped projects with more than $250M originally approved investment.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   project_number,
# MAGIC   project_name,
# MAGIC   country,
# MAGIC   region,
# MAGIC   department,
# MAGIC   ROUND(total_approved_musd, 1) AS total_approved_musd,
# MAGIC   approval_date,
# MAGIC   CASE
# MAGIC     WHEN approval_date IS NULL THEN 'Approval date missing'
# MAGIC     ELSE 'Approval date recorded'
# MAGIC   END AS approval_date_status
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   status = 'Dropped'
# MAGIC   AND total_approved_musd > 250
# MAGIC ORDER BY
# MAGIC   total_approved_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 22: List all Active projects whose first investment came more than 2 years after Board approval

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   COUNT(*) AS total_projects,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS total_investment_musd,
# MAGIC   ROUND(AVG(DATEDIFF(invested_date, approval_date)), 0) AS avg_days_delay,
# MAGIC   ROUND(MIN(DATEDIFF(invested_date, approval_date)), 0) AS min_days_delay,
# MAGIC   ROUND(MAX(DATEDIFF(invested_date, approval_date)), 0) AS max_days_delay
# MAGIC FROM
# MAGIC   `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE
# MAGIC   status = 'Active'
# MAGIC   AND approval_date IS NOT NULL
# MAGIC   AND invested_date IS NOT NULL
# MAGIC   AND DATEDIFF(invested_date, approval_date) > 730

# COMMAND ----------

Question 23: What percentage of projects are Active, Closed, Pending, and Dropped in each region?

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH regional_status AS (
# MAGIC   SELECT
# MAGIC     region,
# MAGIC     status,
# MAGIC     COUNT(*) AS project_count
# MAGIC   FROM
# MAGIC     `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE
# MAGIC     region IS NOT NULL
# MAGIC   GROUP BY
# MAGIC     region,
# MAGIC     status
# MAGIC ),
# MAGIC regional_totals AS (
# MAGIC   SELECT
# MAGIC     region,
# MAGIC     SUM(project_count) AS total_projects
# MAGIC   FROM
# MAGIC     regional_status
# MAGIC   GROUP BY
# MAGIC     region
# MAGIC )
# MAGIC SELECT
# MAGIC   rs.region,
# MAGIC   rt.total_projects,
# MAGIC   ROUND(
# MAGIC     100.0
# MAGIC       * SUM(
# MAGIC         CASE
# MAGIC           WHEN rs.status = 'Active' THEN rs.project_count
# MAGIC           ELSE 0
# MAGIC         END
# MAGIC       )
# MAGIC       / rt.total_projects,
# MAGIC     1
# MAGIC   ) AS active_pct,
# MAGIC   ROUND(
# MAGIC     100.0
# MAGIC       * SUM(
# MAGIC         CASE
# MAGIC           WHEN rs.status = 'Closed' THEN rs.project_count
# MAGIC           ELSE 0
# MAGIC         END
# MAGIC       )
# MAGIC       / rt.total_projects,
# MAGIC     1
# MAGIC   ) AS closed_pct,
# MAGIC   ROUND(
# MAGIC     100.0
# MAGIC       * SUM(
# MAGIC         CASE
# MAGIC           WHEN rs.status = 'Pending' THEN rs.project_count
# MAGIC           ELSE 0
# MAGIC         END
# MAGIC       )
# MAGIC       / rt.total_projects,
# MAGIC     1
# MAGIC   ) AS pending_pct,
# MAGIC   ROUND(
# MAGIC     100.0
# MAGIC       * SUM(
# MAGIC         CASE
# MAGIC           WHEN rs.status = 'Dropped' THEN rs.project_count
# MAGIC           ELSE 0
# MAGIC         END
# MAGIC       )
# MAGIC       / rt.total_projects,
# MAGIC     1
# MAGIC   ) AS dropped_pct
# MAGIC FROM
# MAGIC   regional_status rs
# MAGIC     JOIN regional_totals rt
# MAGIC       ON rs.region = rt.region
# MAGIC GROUP BY
# MAGIC   rs.region,
# MAGIC   rt.total_projects
# MAGIC ORDER BY
# MAGIC   rt.total_projects DESC

# COMMAND ----------

# MAGIC %sql
# MAGIC Question 24: What is the total new renewable generation capacity (MW) of Active and Closed projects, by region, and how many of these projects do not state a capacity?

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH renewable_projects AS (
# MAGIC   SELECT
# MAGIC     project_number,
# MAGIC     project_name,
# MAGIC     region,
# MAGIC     status,
# MAGIC     project_description,
# MAGIC     total_approved_musd,
# MAGIC     CASE
# MAGIC       WHEN
# MAGIC         project_description ILIKE '%MW%'
# MAGIC       THEN
# MAGIC         REGEXP_EXTRACT(project_description, '(\\d+(?:,\\d+)?(?:\\.\\d+)?)\\s*MW', 1)
# MAGIC       ELSE NULL
# MAGIC     END AS mw_capacity_text
# MAGIC   FROM
# MAGIC     `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE
# MAGIC     status IN ('Active', 'Closed')
# MAGIC     AND (
# MAGIC       project_description ILIKE '%solar PV%'
# MAGIC       OR project_description ILIKE '%solar plant%'
# MAGIC       OR project_description ILIKE '%solar power%'
# MAGIC       OR project_description ILIKE '%wind capacity%'
# MAGIC       OR project_description ILIKE '%wind farm%'
# MAGIC       OR project_description ILIKE '%wind power%'
# MAGIC       OR project_description ILIKE '%hydropower%'
# MAGIC       OR project_description ILIKE '%hydro plant%'
# MAGIC       OR project_description ILIKE '%geothermal plant%'
# MAGIC       OR project_description ILIKE '%geothermal power%'
# MAGIC       OR project_description ILIKE '%renewable generation%'
# MAGIC       OR project_description ILIKE '%renewable energy%'
# MAGIC       OR (
# MAGIC         project_name ILIKE '%Renewables%'
# MAGIC         AND project_description ILIKE '%MW%'
# MAGIC       )
# MAGIC     )
# MAGIC     AND project_description NOT ILIKE '%gas-fired%'
# MAGIC     AND project_description NOT ILIKE '%thermal generation%'
# MAGIC     AND project_description NOT ILIKE '%transmission%'
# MAGIC     AND project_description NOT ILIKE '%distribution%'
# MAGIC )
# MAGIC SELECT
# MAGIC   COALESCE(NULLIF(TRIM(region), ''), 'Unknown') AS region,
# MAGIC   status,
# MAGIC   COUNT(*) AS project_count,
# MAGIC   COUNT(mw_capacity_text) AS projects_with_mw,
# MAGIC   COUNT(*) - COUNT(mw_capacity_text) AS projects_without_mw,
# MAGIC   SUM(CAST(REPLACE(mw_capacity_text, ',', '') AS DOUBLE)) AS total_mw_capacity,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS approved_musd
# MAGIC FROM
# MAGIC   renewable_projects
# MAGIC GROUP BY
# MAGIC   region,
# MAGIC   status
# MAGIC ORDER BY
# MAGIC   region,
# MAGIC   status

# COMMAND ----------

Question 25: Summarize IFC's financing for micro, small and medium enterprises, excluding Dropped projects: number of projects, approved amount, top 5 countries, and the main groups of businesses targeted.

# COMMAND ----------

# MAGIC %sqlWITH msme_projects AS (
# MAGIC   SELECT
# MAGIC     project_number,
# MAGIC     country,
# MAGIC     total_approved_musd
# MAGIC   FROM
# MAGIC     `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE
# MAGIC     status <> 'Dropped'
# MAGIC     AND (
# MAGIC       project_description ILIKE '%MSME%'
# MAGIC       OR project_description ILIKE '%SME%'
# MAGIC       OR project_description ILIKE '%small and medium enterprise%'
# MAGIC       OR project_description ILIKE '%micro enterprise%'
# MAGIC       OR project_description ILIKE '%small business%'
# MAGIC       OR project_description ILIKE '%microenterprise%'
# MAGIC       OR project_description ILIKE '%small-and-medium%'
# MAGIC     )
# MAGIC )
# MAGIC SELECT
# MAGIC   COALESCE(NULLIF(TRIM(country), ''), 'Unknown') AS country,
# MAGIC   COUNT(*) AS project_count,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS approved_musd
# MAGIC FROM
# MAGIC   msme_projects
# MAGIC GROUP BY
# MAGIC   country
# MAGIC ORDER BY
# MAGIC   approved_musd DESC
# MAGIC LIMIT 5
# MAGIC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 26: Which projects’ descriptions describe a different financing product than the one recorded in Product Line? Show the count by recorded Product Line and list the projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC product_mentions AS (
# MAGIC   SELECT
# MAGIC     project_number,
# MAGIC     product_line,
# MAGIC     CASE
# MAGIC       WHEN
# MAGIC         project_description ILIKE '%A-loan%'
# MAGIC         OR project_description ILIKE '%long-term loan%'
# MAGIC         OR project_description ILIKE '%senior loan%'
# MAGIC         OR project_description ILIKE '%debt financing%'
# MAGIC         OR project_description ILIKE '%loan will%'
# MAGIC         OR project_description ILIKE '%loan alongside%'
# MAGIC       THEN
# MAGIC         'Loan'
# MAGIC       WHEN
# MAGIC         project_description ILIKE '%equity stake%'
# MAGIC         OR project_description ILIKE '%equity investment%'
# MAGIC         OR project_description ILIKE '%equity participation%'
# MAGIC         OR project_description ILIKE '%minority shareholding%'
# MAGIC         OR project_description ILIKE '%equity will%'
# MAGIC       THEN
# MAGIC         'Equity'
# MAGIC       WHEN
# MAGIC         project_description ILIKE '%guarantee%'
# MAGIC         OR project_description ILIKE '%partial credit guarantee%'
# MAGIC         OR project_description ILIKE '%credit guarantee%'
# MAGIC         OR project_description ILIKE '%risk-sharing guarantee%'
# MAGIC       THEN
# MAGIC         'Guarantee'
# MAGIC       WHEN
# MAGIC         project_description ILIKE '%derivative%'
# MAGIC         OR project_description ILIKE '%swap%'
# MAGIC         OR project_description ILIKE '%hedging%'
# MAGIC         OR project_description ILIKE '%currency hedging%'
# MAGIC         OR project_description ILIKE '%interest rate swap%'
# MAGIC       THEN
# MAGIC         'Risk Management'
# MAGIC       ELSE NULL
# MAGIC     END AS description_product
# MAGIC   FROM
# MAGIC     `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE
# MAGIC     project_description IS NOT NULL
# MAGIC     AND TRIM(project_description) <> ''
# MAGIC )
# MAGIC SELECT
# MAGIC   product_line AS recorded_product_line,
# MAGIC   COUNT(*) AS mismatch_count,
# MAGIC   COUNT(DISTINCT description_product) AS different_products_mentioned
# MAGIC FROM
# MAGIC   product_mentions
# MAGIC WHERE
# MAGIC   description_product IS NOT NULL
# MAGIC   AND product_line IS NOT NULL
# MAGIC   AND TRIM(product_line) <> ''
# MAGIC   AND description_product <> product_line
# MAGIC GROUP BY
# MAGIC   product_line
# MAGIC ORDER BY
# MAGIC   mismatch_count DESC
# MAGIC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 27: Show a bubble chart for the 15 countries with the highest approved investment (excluding Dropped):
# MAGIC x = Loan Investment, y = Equity Investment, size = Total IFC Investment.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   country,
# MAGIC   ROUND(SUM(loan_musd), 1) AS loan_investment_musd,
# MAGIC   ROUND(SUM(equity_musd), 1) AS equity_investment_musd,
# MAGIC   ROUND(SUM(total_approved_musd), 1) AS total_investment_musd,
# MAGIC   COUNT(*) AS project_count
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status <> 'Dropped'
# MAGIC GROUP BY country
# MAGIC ORDER BY SUM(total_approved_musd) DESC
# MAGIC LIMIT 15

# COMMAND ----------

# MAGIC %md
# MAGIC Question 28: Which projects have a Board-approved total that differs from the sum of their product allocations (Loan + Equity + Guarantee + Risk Management) by more than $1M?

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH product_sums AS (
# MAGIC   SELECT 
# MAGIC     project_url,
# MAGIC     project_number,
# MAGIC     project_name,
# MAGIC     country,
# MAGIC     region,
# MAGIC     status,
# MAGIC     product_line,
# MAGIC     ROUND(loan_musd, 1) AS loan_musd,
# MAGIC     ROUND(equity_musd, 1) AS equity_musd,
# MAGIC     ROUND(guarantee_musd, 1) AS guarantee_musd,
# MAGIC     ROUND(risk_mgmt_musd, 1) AS risk_mgmt_musd,
# MAGIC     loan_musd + equity_musd + guarantee_musd + risk_mgmt_musd AS product_sum,
# MAGIC     total_approved_musd,
# MAGIC     ABS((loan_musd + equity_musd + guarantee_musd + risk_mgmt_musd) - total_approved_musd) AS gap
# MAGIC   FROM `workspace`.`ifc_clean`.`projects`
# MAGIC   WHERE project_number IS NOT NULL
# MAGIC )
# MAGIC SELECT 
# MAGIC   project_number,
# MAGIC   project_name,
# MAGIC   country,
# MAGIC   region,
# MAGIC   status,
# MAGIC   product_line,
# MAGIC   loan_musd,
# MAGIC   equity_musd,
# MAGIC   guarantee_musd,
# MAGIC   risk_mgmt_musd,
# MAGIC   ROUND(product_sum, 1) AS product_sum_musd,
# MAGIC   ROUND(total_approved_musd, 1) AS board_total_musd,
# MAGIC   ROUND(gap, 1) AS gap_musd
# MAGIC FROM product_sums
# MAGIC WHERE gap > 1.0
# MAGIC ORDER BY gap DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 29: List multi-product projects (more than one product with a non-zero allocation) and their totals.

# COMMAND ----------

# MAGIC %sql
# MAGIC WITH p AS (
# MAGIC   SELECT *,
# MAGIC          (CASE WHEN loan_musd > 0 THEN 1 ELSE 0 END
# MAGIC         + CASE WHEN equity_musd > 0 THEN 1 ELSE 0 END
# MAGIC         + CASE WHEN guarantee_musd > 0 THEN 1 ELSE 0 END
# MAGIC         + CASE WHEN risk_mgmt_musd > 0 THEN 1 ELSE 0 END) AS product_count,
# MAGIC          loan_musd + equity_musd + guarantee_musd + risk_mgmt_musd AS product_sum
# MAGIC   FROM `workspace`.`ifc_clean`.`projects`
# MAGIC )
# MAGIC SELECT project_url, project_name, country, region, status, product_count,
# MAGIC        ROUND(loan_musd, 1) AS loan_amt_musd,
# MAGIC        ROUND(equity_musd, 1) AS equity_amt_musd,
# MAGIC        ROUND(guarantee_musd, 1) AS guarantee_amt_musd,
# MAGIC        ROUND(risk_mgmt_musd, 1) AS risk_mgmt_amt_musd,
# MAGIC        ROUND(product_sum, 1) AS product_sum_musd,
# MAGIC        ROUND(total_approved_musd, 1) AS board_total_musd,
# MAGIC        ABS(product_sum - total_approved_musd) > 1 AS total_mismatch
# MAGIC FROM p
# MAGIC WHERE product_count > 1
# MAGIC ORDER BY p.total_approved_musd DESC

# COMMAND ----------

# MAGIC %md
# MAGIC Question 30: Provide a heatmap of region vs industry based on total approved investment, excluding Dropped projects.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT region,
# MAGIC        industry,
# MAGIC        ROUND(SUM(total_approved_musd), 1) AS approved_musd,
# MAGIC        COUNT(*) AS approved_projects
# MAGIC FROM `workspace`.`ifc_clean`.`projects`
# MAGIC WHERE status <> 'Dropped'
# MAGIC   AND approval_date IS NOT NULL
# MAGIC GROUP BY region, industry
# MAGIC ORDER BY region, industry