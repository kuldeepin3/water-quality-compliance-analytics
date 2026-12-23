"""
Phase 3: Build SQLite Analytical Warehouse (water_quality.db)
-------------------------------------------------------------
Purpose:
    1. Clean CDC SVI 2022 (-999 sentinel values -> NaN) and assign vulnerability tiers.
    2. Roll up county SVI to 1 row per PWSID via bridge_pws_county (prevents 1:N inflation).
    3. Ingest SDWA_SITE_VISITS.csv (>= 2021-01-01, Active CWS) with deficiency flags.
    4. Compute EPA population size tiers and days-to-return-to-compliance (RTC).
    5. Load all normalized dimension & fact tables into SQLite using sql/01_schema.sql.
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

BASE_DIR = Path("water-quality-compliance-analytics")
RAW_SDWIS = BASE_DIR / "data/raw/sdwis"
RAW_SVI = BASE_DIR / "data/raw/svi_2022_county.csv"
PROC_DIR = BASE_DIR / "data/processed"
SCHEMA_PATH = BASE_DIR / "sql/01_schema.sql"
DB_PATH = PROC_DIR / "water_quality.db"

START_DATE = pd.Timestamp("2021-01-01")


def assign_pop_tier(pop: float) -> str:
    if pd.isna(pop) or pop <= 500:
        return "1. Very Small (<=500)"
    if pop <= 3300:
        return "2. Small (501-3,300)"
    if pop <= 10000:
        return "3. Medium (3,301-10,000)"
    if pop <= 100000:
        return "4. Large (10,001-100,000)"
    return "5. Very Large (>100,000)"


def assign_svi_tier(svi: float) -> str:
    if pd.isna(svi):
        return "Unknown"
    if svi < 0.25:
        return "Low (0.00-0.25)"
    if svi < 0.50:
        return "Low-Moderate (0.25-0.50)"
    if svi < 0.75:
        return "Moderate-High (0.50-0.75)"
    return "High (0.75-1.00)"


def prepare_water_systems() -> pd.DataFrame:
    df = pd.read_csv(PROC_DIR / "dim_water_systems.csv", dtype=str, low_memory=False)
    df["POPULATION_SERVED_COUNT"] = pd.to_numeric(df["POPULATION_SERVED_COUNT"], errors="coerce")
    df["SERVICE_CONNECTIONS_COUNT"] = pd.to_numeric(df["SERVICE_CONNECTIONS_COUNT"], errors="coerce")
    df["POP_SIZE_TIER"] = df["POPULATION_SERVED_COUNT"].apply(assign_pop_tier)
    df.columns = [c.lower() for c in df.columns]
    cols = [
        "pwsid", "pws_name", "primacy_agency_code", "epa_region", "pws_activity_code",
        "pws_type_code", "gw_sw_code", "owner_type_code", "population_served_count",
        "pop_size_tier", "service_connections_count", "primacy_type", "primary_source_code",
        "is_grant_eligible_ind", "is_wholesaler_ind", "city_name", "zip_code", "state_code",
        "outstanding_performer", "source_water_protection_code", "first_reported_date",
    ]
    return df[cols]


def prepare_county_svi() -> pd.DataFrame:
    svi_cols = [
        "FIPS", "STATE", "ST_ABBR", "COUNTY", "E_TOTPOP",
        "EP_POV150", "EP_UNEMP", "EP_NOHSDP", "EP_UNINSUR",
        "RPL_THEME1", "RPL_THEME2", "RPL_THEME3", "RPL_THEME4", "RPL_THEMES",
    ]
    svi = pd.read_csv(RAW_SVI, usecols=svi_cols, dtype={"FIPS": str}, low_memory=False)
    svi["FIPS"] = svi["FIPS"].str.zfill(5)
    num_cols = [
        "E_TOTPOP", "EP_POV150", "EP_UNEMP", "EP_NOHSDP", "EP_UNINSUR",
        "RPL_THEME1", "RPL_THEME2", "RPL_THEME3", "RPL_THEME4", "RPL_THEMES",
    ]
    for c in num_cols:
        svi[c] = pd.to_numeric(svi[c], errors="coerce").replace(-999, np.nan)

    svi = svi.rename(columns={
        "FIPS": "county_fips",
        "STATE": "state_name",
        "ST_ABBR": "state_abbr",
        "COUNTY": "county_name",
        "E_TOTPOP": "e_totpop",
        "EP_POV150": "ep_pov150",
        "EP_UNEMP": "ep_unemp",
        "EP_NOHSDP": "ep_nohsdp",
        "EP_UNINSUR": "ep_uninsur",
        "RPL_THEME1": "rpl_theme1_socioeconomic",
        "RPL_THEME2": "rpl_theme2_household",
        "RPL_THEME3": "rpl_theme3_minority",
        "RPL_THEME4": "rpl_theme4_housing_trans",
        "RPL_THEMES": "rpl_themes_overall",
    })
    svi["svi_tier"] = svi["rpl_themes_overall"].apply(assign_svi_tier)
    return svi.drop_duplicates(subset=["county_fips"])


def prepare_pws_svi(bridge: pd.DataFrame, svi: pd.DataFrame) -> pd.DataFrame:
    merged = bridge.merge(svi, on="county_fips", how="inner")
    rolled = (
        merged.groupby("pwsid", as_index=False)
        .agg(
            counties_served_cnt=("county_fips", "nunique"),
            primary_county_fips=("county_fips", "first"),
            avg_svi_overall=("rpl_themes_overall", "mean"),
            max_svi_overall=("rpl_themes_overall", "max"),
            avg_svi_socioeconomic=("rpl_theme1_socioeconomic", "mean"),
            avg_svi_housing_trans=("rpl_theme4_housing_trans", "mean"),
        )
    )
    rolled["svi_tier"] = rolled["avg_svi_overall"].apply(assign_svi_tier)
    return rolled


def prepare_violations() -> pd.DataFrame:
    v = pd.read_csv(PROC_DIR / "fact_violations.csv", dtype=str, low_memory=False)
    begin_dt = pd.to_datetime(v["NON_COMPL_PER_BEGIN_DATE"], format="%m/%d/%Y", errors="coerce")
    rtc_dt = pd.to_datetime(v["CALCULATED_RTC_DATE"], format="%m/%d/%Y", errors="coerce")

    v["NON_COMPL_PER_BEGIN_DATE"] = begin_dt.dt.strftime("%Y-%m-%d")
    v["CALCULATED_RTC_DATE"] = rtc_dt.dt.strftime("%Y-%m-%d")
    v["VIOL_YEAR"] = begin_dt.dt.year
    v["VIOL_QUARTER"] = begin_dt.dt.to_period("Q").astype(str)
    v["DAYS_TO_RTC"] = (rtc_dt - begin_dt).dt.days
    v.loc[v["DAYS_TO_RTC"] < 0, "DAYS_TO_RTC"] = np.nan
    v["VIOL_MEASURE"] = pd.to_numeric(v["VIOL_MEASURE"], errors="coerce")

    v.columns = [c.lower() for c in v.columns]
    cols = [
        "violation_id", "pwsid", "facility_id", "non_compl_per_begin_date",
        "non_compl_per_end_date", "viol_year", "viol_quarter", "violation_code",
        "violation_category_code", "is_health_based_ind", "contaminant_code",
        "viol_measure", "unit_of_measure", "federal_mcl", "is_major_viol_ind",
        "calculated_rtc_date", "days_to_rtc", "violation_status",
        "public_notification_tier", "rule_code", "rule_group_code", "rule_family_code",
    ]
    return v[cols]


def prepare_site_visits(active_cws_ids: set[str]) -> pd.DataFrame:
    usecols = [
        "PWSID", "VISIT_ID", "VISIT_DATE", "AGENCY_TYPE_CODE", "VISIT_REASON_CODE",
        "MANAGEMENT_OPS_EVAL_CODE", "SOURCE_WATER_EVAL_CODE", "TREATMENT_EVAL_CODE",
        "DISTRIBUTION_EVAL_CODE", "FINANCIAL_EVAL_CODE", "COMPLIANCE_EVAL_CODE",
    ]
    eval_cols = [
        "MANAGEMENT_OPS_EVAL_CODE", "SOURCE_WATER_EVAL_CODE", "TREATMENT_EVAL_CODE",
        "DISTRIBUTION_EVAL_CODE", "FINANCIAL_EVAL_CODE", "COMPLIANCE_EVAL_CODE",
    ]
    chunks = []
    for chunk in pd.read_csv(RAW_SDWIS / "SDWA_SITE_VISITS.csv", usecols=usecols, dtype=str, chunksize=200_000, low_memory=False):
        chunk = chunk[chunk["PWSID"].isin(active_cws_ids)].copy()
        if chunk.empty:
            continue
        dt = pd.to_datetime(chunk["VISIT_DATE"], format="%m/%d/%Y", errors="coerce")
        chunk = chunk[dt >= START_DATE].copy()
        if chunk.empty:
            continue
        chunk["VISIT_DATE"] = dt.loc[chunk.index].dt.strftime("%Y-%m-%d")
        chunk["VISIT_YEAR"] = dt.loc[chunk.index].dt.year
        # EPA codes: 'S' = Significant Deficiency, 'M' = Minor Deficiency
        chunk["HAS_SIGNIFICANT_DEFICIENCY"] = chunk[eval_cols].isin(["S"]).any(axis=1).astype(int)
        chunks.append(chunk)

    visits = pd.concat(chunks, ignore_index=True).drop_duplicates(subset=["PWSID", "VISIT_ID"])
    visits.columns = [c.lower() for c in visits.columns]
    return visits


def main() -> None:
    systems = prepare_water_systems()
    svi = prepare_county_svi()
    bridge = pd.read_csv(PROC_DIR / "bridge_pws_county.csv", dtype=str)
    bridge.columns = [c.lower() for c in bridge.columns]
    bridge = bridge.dropna(subset=["county_fips"]).drop_duplicates(subset=["pwsid", "county_fips"])

    pws_svi = prepare_pws_svi(bridge, svi)
    violations = prepare_violations()
    enforcement = pd.read_csv(PROC_DIR / "fact_enforcement.csv", dtype=str, low_memory=False)
    enforcement.columns = [c.lower() for c in enforcement.columns]
    enforcement = enforcement.drop_duplicates(subset=["violation_id", "enforcement_id"])

    ref_codes = pd.read_csv(PROC_DIR / "dim_ref_codes.csv", dtype=str).drop_duplicates(subset=["VALUE_TYPE", "VALUE_CODE"])
    ref_codes.columns = [c.lower() for c in ref_codes.columns]

    visits = prepare_site_visits(set(systems["pwsid"]))

    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        systems.to_sql("dim_water_systems", conn, if_exists="append", index=False)
        svi.to_sql("dim_county_svi", conn, if_exists="append", index=False)
        bridge.to_sql("bridge_pws_county", conn, if_exists="append", index=False)
        pws_svi.to_sql("dim_pws_svi", conn, if_exists="append", index=False)
        ref_codes.to_sql("dim_ref_codes", conn, if_exists="append", index=False)
        violations.to_sql("fact_violations", conn, if_exists="append", index=False)
        enforcement.to_sql("fact_enforcement", conn, if_exists="append", index=False)
        visits.to_sql("fact_site_visits", conn, if_exists="append", index=False)
        conn.commit()

    print(f"[WAREHOUSE BUILT] {DB_PATH}")
    print(f"  dim_water_systems : {len(systems):,}")
    print(f"  dim_county_svi    : {len(svi):,}")
    print(f"  bridge_pws_county : {len(bridge):,}")
    print(f"  dim_pws_svi       : {len(pws_svi):,}")
    print(f"  fact_violations   : {len(violations):,}")
    print(f"  fact_enforcement  : {len(enforcement):,}")
    print(f"  fact_site_visits  : {len(visits):,}")


if __name__ == "__main__":
    main()
