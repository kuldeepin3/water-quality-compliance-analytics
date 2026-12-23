"""
Phase 2 - Step 2: Data Quality, Missingness & Anomaly Audit
-----------------------------------------------------------
Purpose:
    Inspect processed SDWIS tables before loading into SQLite so we catch:
    - Missingness patterns (especially NULL end dates = ongoing violations)
    - Population outliers or zeros
    - Health-based vs. monitoring/reporting violation mix
    - Unmatched FIPS codes in bridge_pws_county.csv
"""

from pathlib import Path
import pandas as pd

PROC_DIR = Path("water-quality-compliance-analytics/data/processed")
RAW_SVI = Path("water-quality-compliance-analytics/data/raw/svi_2022_county.csv")


def audit_table(name: str, df: pd.DataFrame) -> None:
    print(f"\n================ {name} ({len(df):,} rows x {df.shape[1]} cols) ================")
    null_pct = (df.isna().mean() * 100).round(2)
    null_df = pd.DataFrame({"null_count": df.isna().sum(), "null_pct": null_pct})
    print(null_df[null_df["null_count"] > 0].sort_values("null_pct", ascending=False).to_string())


def main() -> None:
    systems = pd.read_csv(PROC_DIR / "dim_water_systems.csv", dtype=str, low_memory=False)
    systems["POPULATION_SERVED_COUNT"] = pd.to_numeric(systems["POPULATION_SERVED_COUNT"], errors="coerce")
    systems["SERVICE_CONNECTIONS_COUNT"] = pd.to_numeric(systems["SERVICE_CONNECTIONS_COUNT"], errors="coerce")
    audit_table("dim_water_systems", systems)

    print("\n[POPULATION STATS]")
    print(systems["POPULATION_SERVED_COUNT"].describe().to_string())
    print("Zero population systems:", (systems["POPULATION_SERVED_COUNT"] == 0).sum())
    print("Owner Type breakdown:\n", systems["OWNER_TYPE_CODE"].value_counts(dropna=False).to_string())
    print("Source Water (GW/SW) breakdown:\n", systems["GW_SW_CODE"].value_counts(dropna=False).to_string())

    viol = pd.read_csv(PROC_DIR / "fact_violations.csv", dtype=str, low_memory=False)
    audit_table("fact_violations", viol)

    begin_dt = pd.to_datetime(viol["NON_COMPL_PER_BEGIN_DATE"], format="%m/%d/%Y", errors="coerce")
    print(f"\n[VIOLATION DATE RANGE] Min: {begin_dt.min().date()} | Max: {begin_dt.max().date()}")
    print("Violations by Year:\n", begin_dt.dt.year.value_counts().sort_index().to_string())
    print("\nHealth-Based Indicator (IS_HEALTH_BASED_IND):\n", viol["IS_HEALTH_BASED_IND"].value_counts(dropna=False).to_string())
    print("\nViolation Category (VIOLATION_CATEGORY_CODE):\n", viol["VIOLATION_CATEGORY_CODE"].value_counts(dropna=False).to_string())
    print("\nViolation Status (VIOLATION_STATUS):\n", viol["VIOLATION_STATUS"].value_counts(dropna=False).to_string())

    bridge = pd.read_csv(PROC_DIR / "bridge_pws_county.csv", dtype=str)
    missing_fips = bridge[bridge["COUNTY_FIPS"].isna()]
    print(f"\n[BRIDGE MISSING FIPS] {len(missing_fips):,} rows missing COUNTY_FIPS. Top states:")
    print(missing_fips["STATE_CODE"].value_counts(dropna=False).head(10).to_string())

    print(f"\n[CDC SVI CHECK] svi_2022_county.csv exists: {RAW_SVI.exists()}")


if __name__ == "__main__":
    main()
