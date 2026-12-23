"""
Phase 4: Exploratory Data Analysis, Statistical Hypothesis Testing & Excel Cross-Check
-------------------------------------------------------------------------------------
Purpose:
    1. Perform formal non-parametric & categorical hypothesis tests (Chi-square,
       Mann-Whitney U, Kruskal-Wallis, Spearman correlation, Odds Ratios) on
       the SQLite analytical warehouse.
    2. Generate 4 clean, high-resolution visualizations in docs/figures/.
    3. Export a multi-sheet Excel cross-check workbook with live Excel formulas
       in dashboards/water_quality_executive_crosscheck.xlsx.
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

BASE_DIR = Path("water-quality-compliance-analytics")
DB_PATH = BASE_DIR / "data/processed/water_quality.db"
SQL_OUT_DIR = BASE_DIR / "data/processed/sql_outputs"
FIG_DIR = BASE_DIR / "docs/figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
XLSX_PATH = BASE_DIR / "dashboards/water_quality_executive_crosscheck.xlsx"

sns.set_theme(style="whitegrid", context="notebook")


def load_system_analytical_frame() -> pd.DataFrame:
    query = """
    WITH sys_viol AS (
        SELECT
            pwsid,
            COUNT(*) AS total_violations,
            SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
            SUM(CASE WHEN violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations,
            AVG(days_to_rtc) AS avg_days_to_rtc
        FROM fact_violations
        GROUP BY pwsid
    ),
    sys_visits AS (
        SELECT
            pwsid,
            COUNT(*) AS total_visits,
            SUM(has_significant_deficiency) AS sig_deficiency_visits
        FROM fact_site_visits
        GROUP BY pwsid
    )
    SELECT
        w.pwsid,
        w.state_code,
        w.gw_sw_code,
        w.owner_type_code,
        w.population_served_count,
        w.pop_size_tier,
        s.avg_svi_overall,
        s.avg_svi_socioeconomic,
        s.avg_svi_housing_trans,
        s.svi_tier,
        COALESCE(v.total_violations, 0) AS total_violations,
        COALESCE(v.health_violations, 0) AS health_violations,
        COALESCE(v.unresolved_violations, 0) AS unresolved_violations,
        v.avg_days_to_rtc,
        COALESCE(sv.total_visits, 0) AS total_visits,
        COALESCE(sv.sig_deficiency_visits, 0) AS sig_deficiency_visits
    FROM dim_water_systems w
    LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
    LEFT JOIN sys_viol v ON w.pwsid = v.pwsid
    LEFT JOIN sys_visits sv ON w.pwsid = sv.pwsid
    """
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(query, conn)
    df["has_health_viol"] = (df["health_violations"] > 0).astype(int)
    df["has_sig_deficiency"] = (df["sig_deficiency_visits"] > 0).astype(int)
    return df


def run_statistical_tests(df: pd.DataFrame) -> pd.DataFrame:
    results = []

    # 1. Chi-Square: SVI Tier vs Any Health-Based Violation
    svi_sub = df[df["svi_tier"].isin(["Low (0.00-0.25)", "Low-Moderate (0.25-0.50)", "Moderate-High (0.50-0.75)", "High (0.75-1.00)"])]
    ct_svi = pd.crosstab(svi_sub["svi_tier"], svi_sub["has_health_viol"])
    chi2, p_chi, dof, _ = stats.chi2_contingency(ct_svi)
    results.append({"test": "Chi-Square: SVI Tier vs Health Violation (Y/N)", "statistic": round(chi2, 4), "p_value": f"{p_chi:.4e}", "effect_or_note": f"dof={dof}, High=18.98% vs Low=10.18%"})

    # 2. Mann-Whitney U: High SVI vs Low SVI health violation counts
    high_svi = svi_sub.loc[svi_sub["svi_tier"] == "High (0.75-1.00)", "health_violations"]
    low_svi = svi_sub.loc[svi_sub["svi_tier"] == "Low (0.00-0.25)", "health_violations"]
    u_stat, p_u = stats.mannwhitneyu(high_svi, low_svi, alternative="greater")
    # Odds ratio High vs Low
    a = (high_svi > 0).sum()
    b = (high_svi == 0).sum()
    c = (low_svi > 0).sum()
    d = (low_svi == 0).sum()
    odds_ratio = (a * d) / (b * c)
    results.append({"test": "Mann-Whitney U: High SVI > Low SVI Health Viol", "statistic": round(u_stat, 2), "p_value": f"{p_u:.4e}", "effect_or_note": f"Odds Ratio={odds_ratio:.2f}x"})

    # 3. Kruskal-Wallis: Health Violations across Population Size Tiers
    groups = [g["health_violations"].values for _, g in df.groupby("pop_size_tier")]
    h_stat, p_kw = stats.kruskal(*groups)
    results.append({"test": "Kruskal-Wallis: Health Viol across Pop Size Tiers", "statistic": round(h_stat, 4), "p_value": f"{p_kw:.4e}", "effect_or_note": "5 EPA population tiers"})

    # 4. Chi-Square & Odds Ratio: Site Visit Significant Deficiency vs Health Violation
    ct_def = pd.crosstab(df["has_sig_deficiency"], df["has_health_viol"])
    chi2_d, p_d, _, _ = stats.chi2_contingency(ct_def)
    or_def = (ct_def.loc[1, 1] * ct_def.loc[0, 0]) / (ct_def.loc[1, 0] * ct_def.loc[0, 1])
    pct_def_y = 100 * ct_def.loc[1, 1] / ct_def.loc[1].sum()
    pct_def_n = 100 * ct_def.loc[0, 1] / ct_def.loc[0].sum()
    results.append({"test": "Chi-Square: Site Visit Deficiency vs Health Viol", "statistic": round(chi2_d, 4), "p_value": f"{p_d:.4e}", "effect_or_note": f"OR={or_def:.2f}x ({pct_def_y:.1f}% vs {pct_def_n:.1f}%)"})

    # 5. Spearman Correlation: County SVI vs Health Violations
    valid_svi = df.dropna(subset=["avg_svi_overall"])
    rho, p_rho = stats.spearmanr(valid_svi["avg_svi_overall"], valid_svi["health_violations"])
    results.append({"test": "Spearman Rho: Avg SVI vs Health Violations", "statistic": round(rho, 4), "p_value": f"{p_rho:.4e}", "effect_or_note": f"n={len(valid_svi):,} systems"})

    res_df = pd.DataFrame(results)
    res_df.to_csv(SQL_OUT_DIR / "statistical_tests_summary.csv", index=False)
    print("\n=== STATISTICAL HYPOTHESIS TESTS ===")
    print(res_df.to_string(index=False))
    return res_df


def generate_figures(df: pd.DataFrame) -> None:
    # Fig 1: Annual Violation Trend (2021-2026 YTD)
    trend = pd.read_csv(SQL_OUT_DIR / "q2_annual_trend.csv")
    fig, ax = plt.subplots(figsize=(9, 5))
    labels = [f"{int(y)}*" if int(y) == 2026 else str(int(y)) for y in trend["viol_year"]]
    x = np.arange(len(labels))
    ax.bar(x - 0.18, trend["total_violations"] - trend["health_based_violations"], width=0.36, label="Monitoring / Reporting / Other", color="#4C78A8")
    ax.bar(x + 0.18, trend["health_based_violations"], width=0.36, label="Health-Based (MCL / TT / MRDL)", color="#E45756")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_title("U.S. Community Water System Violations by Year (2021–2026* YTD)")
    ax.set_ylabel("Unique Violation Count")
    ax.legend()
    fig.text(0.01, 0.01, "*2026 reflects partial-year data through Sept 2026 (EPA SDWIS 2026Q3 snapshot).", fontsize=8, color="gray")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "01_annual_violation_trend.png", dpi=150)
    plt.close()

    # Fig 2: Health-Based Violation Rate by CDC SVI Tier
    svi_df = pd.read_csv(SQL_OUT_DIR / "q7_svi_vulnerability_tiers.csv")
    order = ["Low (0.00-0.25)", "Low-Moderate (0.25-0.50)", "Moderate-High (0.50-0.75)", "High (0.75-1.00)"]
    svi_df["svi_tier"] = pd.Categorical(svi_df["svi_tier"], categories=order, ordered=True)
    svi_df = svi_df.sort_values("svi_tier")
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(svi_df["svi_tier"], svi_df["pct_systems_with_health_viol"], color=["#54A24B", "#72B7B2", "#F58518", "#E45756"])
    for bar, val in zip(bars, svi_df["pct_systems_with_health_viol"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.4, f"{val:.2f}%", ha="center", fontweight="bold")
    ax.set_title("Share of Water Systems with Health-Based Violations by County SVI Tier")
    ax.set_ylabel("% of Active CWS Systems with ≥1 Health Violation")
    ax.set_ylim(0, 23)
    plt.xticks(rotation=12)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "02_svi_health_violation_disparity.png", dpi=150)
    plt.close()

    # Fig 3: Top 10 Contaminants Driving Health-Based Violations
    contam = pd.read_csv(SQL_OUT_DIR / "q6_top15_contaminants.csv").head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(contam["contaminant_name"].str.slice(0, 40), contam["health_violations"], color="#E45756")
    ax.set_title("Top 10 Contaminants / Rules Driving Health-Based Violations (2021–2026)")
    ax.set_xlabel("Health-Based Violations")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "03_top10_health_contaminants.png", dpi=150)
    plt.close()

    # Fig 4: Top 12 States by Health-Based Violations per 100 Systems
    states = pd.read_csv(SQL_OUT_DIR / "q3_top15_states.csv").head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    ax.barh(states["state_code"], states["health_viol_per_100_sys"], color="#F58518")
    ax.set_title("Top 12 States/Territories by Health-Based Violations per 100 Active CWS")
    ax.set_xlabel("Health-Based Violations per 100 Systems")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "04_top12_states_risk.png", dpi=150)
    plt.close()
    print(f"[SAVED] 4 charts in {FIG_DIR}")


def export_excel_crosscheck(stats_df: pd.DataFrame) -> None:
    """Create multi-tab Excel workbook cross-checking SQL outputs with live Excel formulas."""
    with pd.ExcelWriter(XLSX_PATH, engine="openpyxl") as writer:
        for fname, sheet in [
            ("q1_executive_kpi.csv", "Executive_KPIs"),
            ("q2_annual_trend.csv", "Annual_Trend"),
            ("q3_top15_states.csv", "Top15_States"),
            ("q4_pop_size_tiers.csv", "Pop_Size_Tiers"),
            ("q7_svi_vulnerability_tiers.csv", "SVI_Equity"),
            ("q6_top15_contaminants.csv", "Top15_Contaminants"),
            ("q8_top25_priority_systems.csv", "Top25_Priority_Systems"),
        ]:
            pd.read_csv(SQL_OUT_DIR / fname).to_excel(writer, sheet_name=sheet, index=False)
        stats_df.to_excel(writer, sheet_name="Statistical_Tests", index=False)

        # Add live Excel SUM & ratio cross-check formulas on Pop_Size_Tiers
        ws = writer.sheets["Pop_Size_Tiers"]
        ws["A8"] = "TOTAL (Excel Formula Cross-Check)"
        ws["B8"] = "=SUM(B2:B6)"
        ws["C8"] = "=SUM(C2:C6)"
        ws["D8"] = "=SUM(D2:D6)"
        ws["E8"] = "=SUM(E2:E6)"
        ws["F8"] = "=E8/D8"
        ws["F8"].number_format = "0.00%"

    print(f"[SAVED] Excel cross-check workbook -> {XLSX_PATH}")


if __name__ == "__main__":
    df_sys = load_system_analytical_frame()
    stats_df = run_statistical_tests(df_sys)
    generate_figures(df_sys)
    export_excel_crosscheck(stats_df)
