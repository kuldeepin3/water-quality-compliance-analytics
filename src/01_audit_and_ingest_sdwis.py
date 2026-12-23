"""
Phase 2 - Step 1: EPA SDWIS Data Audit & Chunked Ingestion
---------------------------------------------------------
Purpose:
    1. Audit raw SDWIS tables for completeness, activity status, and system types.
    2. Scope to Active ('A') Community Water Systems ('CWS') and violations
       beginning on or after 2021-01-01 (5+ year operational window).
    3. Stream the 4.15 GB SDWA_VIOLATIONS_ENFORCEMENT.csv in chunks to avoid
       out-of-memory errors.
    4. Separate denormalized Violation-Enforcement rows into:
       - fact_violations.csv (1 row per unique VIOLATION_ID)
       - fact_enforcement.csv (1 row per VIOLATION_ID x ENFORCEMENT_ID)
       so downstream aggregations never overcount violations.
"""

from pathlib import Path
import pandas as pd

RAW_DIR = Path("water-quality-compliance-analytics/data/raw/sdwis")
OUT_DIR = Path("water-quality-compliance-analytics/data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = pd.Timestamp("2021-01-01")


def ingest_water_systems() -> pd.DataFrame:
    """Load, audit, and scope public water systems to Active CWS."""
    cols = [
        "SUBMISSIONYEARQUARTER",
        "PWSID",
        "PWS_NAME",
        "PRIMACY_AGENCY_CODE",
        "EPA_REGION",
        "PWS_ACTIVITY_CODE",
        "PWS_TYPE_CODE",
        "GW_SW_CODE",
        "OWNER_TYPE_CODE",
        "POPULATION_SERVED_COUNT",
        "SERVICE_CONNECTIONS_COUNT",
        "PRIMACY_TYPE",
        "PRIMARY_SOURCE_CODE",
        "IS_GRANT_ELIGIBLE_IND",
        "IS_WHOLESALER_IND",
        "CITY_NAME",
        "ZIP_CODE",
        "STATE_CODE",
        "OUTSTANDING_PERFORMER",
        "SOURCE_WATER_PROTECTION_CODE",
        "FIRST_REPORTED_DATE",
    ]
    df = pd.read_csv(
        RAW_DIR / "SDWA_PUB_WATER_SYSTEMS.csv",
        usecols=cols,
        dtype=str,
        low_memory=False,
    )
    print(f"[AUDIT] Raw Water Systems rows: {len(df):,}")
    print("[AUDIT] Activity Code breakdown:\n", df["PWS_ACTIVITY_CODE"].value_counts(dropna=False).to_string())
    print("[AUDIT] System Type breakdown (Active only):\n",
          df.loc[df["PWS_ACTIVITY_CODE"] == "A", "PWS_TYPE_CODE"].value_counts(dropna=False).to_string())

    scoped = df[(df["PWS_ACTIVITY_CODE"] == "A") & (df["PWS_TYPE_CODE"] == "CWS")].copy()
    scoped["POPULATION_SERVED_COUNT"] = pd.to_numeric(scoped["POPULATION_SERVED_COUNT"], errors="coerce")
    scoped["SERVICE_CONNECTIONS_COUNT"] = pd.to_numeric(scoped["SERVICE_CONNECTIONS_COUNT"], errors="coerce")
    scoped = scoped.drop_duplicates(subset=["PWSID"])

    scoped.to_csv(OUT_DIR / "dim_water_systems.csv", index=False)
    print(f"[SAVED] dim_water_systems.csv -> {len(scoped):,} Active CWS systems\n")
    return scoped


def ingest_violations_and_enforcement(active_cws_ids: set[str]) -> None:
    """Stream 4.15 GB violations file in chunks, filter, and split violations vs enforcement."""
    viol_cols = [
        "PWSID",
        "VIOLATION_ID",
        "FACILITY_ID",
        "NON_COMPL_PER_BEGIN_DATE",
        "NON_COMPL_PER_END_DATE",
        "VIOLATION_CODE",
        "VIOLATION_CATEGORY_CODE",
        "IS_HEALTH_BASED_IND",
        "CONTAMINANT_CODE",
        "VIOL_MEASURE",
        "UNIT_OF_MEASURE",
        "FEDERAL_MCL",
        "IS_MAJOR_VIOL_IND",
        "CALCULATED_RTC_DATE",
        "VIOLATION_STATUS",
        "PUBLIC_NOTIFICATION_TIER",
        "RULE_CODE",
        "RULE_GROUP_CODE",
        "RULE_FAMILY_CODE",
    ]
    enf_cols = [
        "PWSID",
        "VIOLATION_ID",
        "ENFORCEMENT_ID",
        "ENFORCEMENT_DATE",
        "ENFORCEMENT_ACTION_TYPE_CODE",
        "ENF_ACTION_CATEGORY",
    ]
    usecols = list(dict.fromkeys(viol_cols + enf_cols))

    viol_chunks = []
    enf_chunks = []
    total_raw_rows = 0
    total_scoped_rows = 0

    reader = pd.read_csv(
        RAW_DIR / "SDWA_VIOLATIONS_ENFORCEMENT.csv",
        usecols=usecols,
        dtype=str,
        chunksize=250_000,
        low_memory=False,
    )

    for i, chunk in enumerate(reader, start=1):
        total_raw_rows += len(chunk)
        chunk = chunk[chunk["PWSID"].isin(active_cws_ids)].copy()
        if chunk.empty:
            continue

        begin_dt = pd.to_datetime(chunk["NON_COMPL_PER_BEGIN_DATE"], format="%m/%d/%Y", errors="coerce")
        chunk = chunk[begin_dt >= START_DATE].copy()
        if chunk.empty:
            continue

        total_scoped_rows += len(chunk)
        viol_chunks.append(chunk[viol_cols].drop_duplicates(subset=["VIOLATION_ID"]))

        enf_sub = chunk[enf_cols].dropna(subset=["ENFORCEMENT_ID"])
        if not enf_sub.empty:
            enf_chunks.append(enf_sub.drop_duplicates(subset=["VIOLATION_ID", "ENFORCEMENT_ID"]))

        if i % 10 == 0:
            print(f"  ...processed {total_raw_rows:,} raw rows so far")

    print(f"[AUDIT] Total raw violation-enforcement rows scanned: {total_raw_rows:,}")
    print(f"[AUDIT] Scoped rows (Active CWS, >= 2021-01-01) before dedup: {total_scoped_rows:,}")

    fact_violations = pd.concat(viol_chunks, ignore_index=True).drop_duplicates(subset=["VIOLATION_ID"])
    fact_violations.to_csv(OUT_DIR / "fact_violations.csv", index=False)
    print(f"[SAVED] fact_violations.csv -> {len(fact_violations):,} unique violations")

    fact_enforcement = pd.concat(enf_chunks, ignore_index=True).drop_duplicates(subset=["VIOLATION_ID", "ENFORCEMENT_ID"])
    fact_enforcement.to_csv(OUT_DIR / "fact_enforcement.csv", index=False)
    print(f"[SAVED] fact_enforcement.csv -> {len(fact_enforcement):,} unique enforcement actions\n")


def ingest_geo_and_reference(systems_df: pd.DataFrame) -> None:
    """Build PWS-to-County FIPS bridge and copy reference lookup tables."""
    active_cws_ids = set(systems_df["PWSID"])
    geo = pd.read_csv(
        RAW_DIR / "SDWA_GEOGRAPHIC_AREAS.csv",
        usecols=["PWSID", "AREA_TYPE_CODE", "STATE_SERVED", "ANSI_ENTITY_CODE", "COUNTY_SERVED"],
        dtype=str,
        low_memory=False,
    )
    geo = geo[(geo["PWSID"].isin(active_cws_ids)) & (geo["AREA_TYPE_CODE"] == "CN")].copy()
    geo = geo.merge(systems_df[["PWSID", "STATE_CODE"]], on="PWSID", how="left")
    geo["EFFECTIVE_STATE"] = geo["STATE_SERVED"].fillna(geo["STATE_CODE"])

    ansi = pd.read_csv(RAW_DIR / "SDWA_REF_ANSI_AREAS.csv", dtype=str)
    ansi["COUNTY_FIPS"] = ansi["ANSI_STATE_CODE"].str.zfill(2) + ansi["ANSI_ENTITY_CODE"].str.zfill(3)

    county_geo = geo[geo["ANSI_ENTITY_CODE"].notna() & geo["EFFECTIVE_STATE"].notna()].copy()
    county_geo["ANSI_ENTITY_CODE"] = county_geo["ANSI_ENTITY_CODE"].str.zfill(3)
    county_geo = county_geo.merge(
        ansi[["STATE_CODE", "ANSI_ENTITY_CODE", "COUNTY_FIPS", "ANSI_NAME"]].drop_duplicates(),
        left_on=["EFFECTIVE_STATE", "ANSI_ENTITY_CODE"],
        right_on=["STATE_CODE", "ANSI_ENTITY_CODE"],
        how="left",
    )
    bridge = county_geo[["PWSID", "EFFECTIVE_STATE", "COUNTY_SERVED", "COUNTY_FIPS"]].rename(
        columns={"EFFECTIVE_STATE": "STATE_CODE"}
    ).drop_duplicates()
    bridge.to_csv(OUT_DIR / "bridge_pws_county.csv", index=False)
    print(f"[SAVED] bridge_pws_county.csv -> {len(bridge):,} PWS-county mappings "
          f"(unique PWSIDs: {bridge['PWSID'].nunique():,}, missing FIPS: {bridge['COUNTY_FIPS'].isna().sum():,})")

    ref = pd.read_csv(RAW_DIR / "SDWA_REF_CODE_VALUES.csv", dtype=str)
    ref.to_csv(OUT_DIR / "dim_ref_codes.csv", index=False)
    print(f"[SAVED] dim_ref_codes.csv -> {len(ref):,} reference codes")


if __name__ == "__main__":
    systems = ingest_water_systems()
    cws_ids = set(systems["PWSID"])
    ingest_violations_and_enforcement(cws_ids)
    ingest_geo_and_reference(systems)
