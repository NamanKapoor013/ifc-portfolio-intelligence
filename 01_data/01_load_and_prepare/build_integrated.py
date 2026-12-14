# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE SCHEMA IF NOT EXISTS workspace.ifc_gold;
# MAGIC
# MAGIC CREATE OR REPLACE TABLE workspace.ifc_gold.portfolio_integrated AS
# MAGIC SELECT p.*,
# MAGIC        m.client_id, m.client_name,
# MAGIC        try_cast(m.internal_risk_rating AS INT)                       AS internal_risk_rating,
# MAGIC        m.currency, m.climate_flag, m.performance_status,
# MAGIC        try_cast(m.disbursed_musd AS DOUBLE)                          AS disbursed_musd,
# MAGIC        try_cast(try_cast(m.days_since_last_review AS DOUBLE) AS INT) AS days_since_last_review,
# MAGIC        m.project_url IS NOT NULL                                     AS has_monitoring_record
# MAGIC FROM workspace.ifc_clean.projects p
# MAGIC LEFT JOIN workspace.ifc_clean.monitoring_raw m
# MAGIC        ON p.project_url = m.project_url;
# MAGIC
# MAGIC SELECT COUNT(*) AS rows, COUNT_IF(has_monitoring_record) AS matched
# MAGIC FROM workspace.ifc_gold.portfolio_integrated;