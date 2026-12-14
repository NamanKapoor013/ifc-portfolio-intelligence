# Databricks notebook source
CATALOG  = "workspace"
RAW_PATH = f"/Volumes/{CATALOG}/ifc_raw/raw_files"
CLEAN    = f"{CATALOG}.ifc_clean"
GOLD     = f"{CATALOG}.ifc_gold"
AGENT    = f"{CATALOG}.ifc_agent"
LGD      = 0.60   # loss rate for Past Due projects (WS2)

for s in ["ifc_clean", "ifc_gold", "ifc_agent"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{s}")