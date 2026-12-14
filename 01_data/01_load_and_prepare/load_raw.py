# Databricks notebook source
# MAGIC %run "/Shared/ANJS Consulting Solution/00_setup/00_config/config"

# COMMAND ----------

import re

# Short names for the long money columns (all values are USD millions)
RENAME = {
    "IFC investment for Risk Management(Million - USD)":       "risk_mgmt_musd",
    "IFC investment for Guarantee(Million - USD)":             "guarantee_musd",
    "IFC investment for Loan(Million - USD)":                  "loan_musd",
    "IFC investment for Equity(Million - USD)":                "equity_musd",
    "Total IFC investment as approved by Board(Million - USD)":"total_board_approved_musd",
    "IFC Disbursed Amount(Million - USD)":                     "disbursed_musd",
}

def clean_name(c):
    return RENAME.get(c) or re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_")

for name, file in [("projects_raw",   "synthetic_ifc_projects_5000.csv"),
                   ("monitoring_raw", "synthetic_project_monitoring.csv")]:
    df = (spark.read.option("header", True).option("multiLine", True).option("escape", '"')
               .csv(f"{RAW_PATH}/{file}"))
    df = df.toDF(*[clean_name(c) for c in df.columns])
    df.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(f"{CLEAN}.{name}")

display(spark.sql(f"""
  SELECT 'projects_raw' AS t, COUNT(*) AS n FROM {CLEAN}.projects_raw
  UNION ALL SELECT 'monitoring_raw', COUNT(*) FROM {CLEAN}.monitoring_raw"""))