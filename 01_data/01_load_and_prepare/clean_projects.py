# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE workspace.ifc_clean.projects AS
# MAGIC SELECT
# MAGIC   project_url, project_number, project_name, document_type, product_line,
# MAGIC   CASE region WHEN 'Latin America' THEN 'Latin America & Caribbean'
# MAGIC               WHEN 'Middle East'   THEN 'Middle East & North Africa'
# MAGIC               ELSE region END                                   AS region,
# MAGIC   region                                                       AS region_original,
# MAGIC   country, wb_country_code, industry, department, status,
# MAGIC   environmental_category, project_description,
# MAGIC   try_cast(date_disclosed        AS DATE) AS date_disclosed,
# MAGIC   try_cast(projected_board_date  AS DATE) AS projected_board_date,
# MAGIC   try_cast(ifc_approval_date     AS DATE) AS approval_date,
# MAGIC   try_cast(ifc_signed_date       AS DATE) AS signed_date,
# MAGIC   try_cast(ifc_invested_date     AS DATE) AS invested_date,
# MAGIC   try_cast(as_of_date            AS DATE) AS as_of_date,
# MAGIC   try_cast(loan_musd       AS DOUBLE) AS loan_musd,
# MAGIC   try_cast(equity_musd     AS DOUBLE) AS equity_musd,
# MAGIC   try_cast(guarantee_musd  AS DOUBLE) AS guarantee_musd,
# MAGIC   try_cast(risk_mgmt_musd  AS DOUBLE) AS risk_mgmt_musd,
# MAGIC   try_cast(total_board_approved_musd AS DOUBLE) AS total_approved_musd,
# MAGIC   -- data-quality flags
# MAGIC   try_cast(ifc_signed_date AS DATE) < try_cast(ifc_approval_date AS DATE) AS dq_signed_before_approval,
# MAGIC   abs(try_cast(total_board_approved_musd AS DOUBLE)
# MAGIC       - (try_cast(loan_musd AS DOUBLE) + try_cast(equity_musd AS DOUBLE)
# MAGIC        + try_cast(guarantee_musd AS DOUBLE) + try_cast(risk_mgmt_musd AS DOUBLE))) > 1 AS dq_total_mismatch,
# MAGIC   wb_country_code IS NULL                                      AS dq_missing_country_code,
# MAGIC   region = 'North America'                                     AS dq_unexpected_region
# MAGIC FROM workspace.ifc_clean.projects_raw;
# MAGIC
# MAGIC SELECT COUNT(*) AS rows, COUNT_IF(dq_signed_before_approval) AS signed_before_approval,
# MAGIC        COUNT_IF(dq_total_mismatch) AS total_mismatch, COUNT_IF(dq_missing_country_code) AS missing_code,
# MAGIC        COUNT_IF(dq_unexpected_region) AS north_america
# MAGIC FROM workspace.ifc_clean.projects;