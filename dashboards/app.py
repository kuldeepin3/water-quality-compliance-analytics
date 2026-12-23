"""
Interactive Web Dashboard (Flask + SQLite + Plotly.js)
------------------------------------------------------
Connects directly to data/processed/water_quality.db and serves a live,
filterable executive BI dashboard on http://127.0.0.1:5050.
"""

from pathlib import Path
import sqlite3
from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data/processed/water_quality.db"

app = Flask(__name__, template_folder="templates")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_filter_clause(state: str, svi_tier: str, pop_tier: str) -> tuple[str, list]:
    clauses = ["1=1"]
    params = []
    if state and state != "ALL":
        clauses.append("w.state_code = ?")
        params.append(state)
    if svi_tier and svi_tier != "ALL":
        clauses.append("s.svi_tier = ?")
        params.append(svi_tier)
    if pop_tier and pop_tier != "ALL":
        clauses.append("w.pop_size_tier = ?")
        params.append(pop_tier)
    return " AND ".join(clauses), params


@app.route("/")
def index():
    with get_conn() as conn:
        states = [r[0] for r in conn.execute("SELECT DISTINCT state_code FROM dim_water_systems WHERE state_code IS NOT NULL ORDER BY state_code")]
        svi_tiers = ["Low (0.00-0.25)", "Low-Moderate (0.25-0.50)", "Moderate-High (0.50-0.75)", "High (0.75-1.00)"]
        pop_tiers = [r[0] for r in conn.execute("SELECT DISTINCT pop_size_tier FROM dim_water_systems ORDER BY pop_size_tier")]
    return render_template("index.html", states=states, svi_tiers=svi_tiers, pop_tiers=pop_tiers)


@app.route("/api/dashboard")
def api_dashboard():
    state = request.args.get("state", "ALL")
    svi_tier = request.args.get("svi_tier", "ALL")
    pop_tier = request.args.get("pop_tier", "ALL")
    where_sql, params = build_filter_clause(state, svi_tier, pop_tier)

    with get_conn() as conn:
        # 1. KPI Summary
        kpi_sql = f"""
            SELECT
                COUNT(DISTINCT w.pwsid) AS active_systems,
                COALESCE(SUM(w.population_served_count), 0) AS pop_served
            FROM dim_water_systems w
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            WHERE {where_sql}
        """
        sys_kpi = dict(conn.execute(kpi_sql, params).fetchone())

        viol_kpi_sql = f"""
            SELECT
                COUNT(v.violation_id) AS total_violations,
                COALESCE(SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END), 0) AS health_violations,
                COALESCE(SUM(CASE WHEN v.violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END), 0) AS unresolved_violations,
                ROUND(AVG(v.days_to_rtc), 1) AS avg_days_to_rtc
            FROM fact_violations v
            JOIN dim_water_systems w ON v.pwsid = w.pwsid
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            WHERE {where_sql}
        """
        viol_kpi = dict(conn.execute(viol_kpi_sql, params).fetchone())
        kpis = {**sys_kpi, **viol_kpi}

        # 2. Annual Trend
        trend_sql = f"""
            SELECT
                v.viol_year,
                COUNT(v.violation_id) AS total_violations,
                SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations
            FROM fact_violations v
            JOIN dim_water_systems w ON v.pwsid = w.pwsid
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            WHERE {where_sql}
            GROUP BY v.viol_year
            ORDER BY v.viol_year
        """
        trend = [dict(r) for r in conn.execute(trend_sql, params).fetchall()]

        # 3. SVI Equity
        svi_sql = f"""
            SELECT
                s.svi_tier,
                COUNT(DISTINCT w.pwsid) AS total_systems,
                ROUND(100.0 * COUNT(DISTINCT CASE WHEN v.is_health_based_ind = 'Y' THEN v.pwsid END)
                      / NULLIF(COUNT(DISTINCT w.pwsid), 0), 2) AS pct_health_sys
            FROM dim_water_systems w
            JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            LEFT JOIN fact_violations v ON w.pwsid = v.pwsid
            WHERE {where_sql} AND s.svi_tier != 'Unknown'
            GROUP BY s.svi_tier
        """
        svi_data = [dict(r) for r in conn.execute(svi_sql, params).fetchall()]

        # 4. Top 10 Contaminants
        contam_sql = f"""
            SELECT
                COALESCE(r.value_description, v.contaminant_code) AS contaminant,
                COUNT(v.violation_id) AS health_violations
            FROM fact_violations v
            JOIN dim_water_systems w ON v.pwsid = w.pwsid
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            LEFT JOIN dim_ref_codes r ON v.contaminant_code = r.value_code AND r.value_type = 'CONTAMINANT_CODE'
            WHERE {where_sql} AND v.is_health_based_ind = 'Y'
            GROUP BY contaminant
            ORDER BY health_violations DESC
            LIMIT 10
        """
        contaminants = [dict(r) for r in conn.execute(contam_sql, params).fetchall()]

        # 5. Top 15 States
        states_sql = f"""
            SELECT
                w.state_code,
                COUNT(DISTINCT w.pwsid) AS total_systems,
                SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
                ROUND(100.0 * SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END)
                      / NULLIF(COUNT(DISTINCT w.pwsid), 0), 2) AS health_per_100
            FROM dim_water_systems w
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            LEFT JOIN fact_violations v ON w.pwsid = v.pwsid
            WHERE {where_sql} AND w.state_code IS NOT NULL
            GROUP BY w.state_code
            HAVING COUNT(DISTINCT w.pwsid) >= 10
            ORDER BY health_per_100 DESC
            LIMIT 15
        """
        top_states = [dict(r) for r in conn.execute(states_sql, params).fetchall()]

        # 6. Top 20 Priority Systems
        priority_sql = f"""
            WITH sys_viol AS (
                SELECT
                    pwsid,
                    SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
                    SUM(CASE WHEN violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations
                FROM fact_violations
                GROUP BY pwsid
            ),
            sys_visits AS (
                SELECT pwsid, SUM(has_significant_deficiency) AS sig_deficiencies
                FROM fact_site_visits
                GROUP BY pwsid
            )
            SELECT
                w.pwsid,
                w.pws_name,
                w.state_code,
                w.pop_size_tier,
                w.population_served_count,
                ROUND(COALESCE(s.avg_svi_overall, 0), 3) AS avg_svi,
                COALESCE(v.health_violations, 0) AS health_violations,
                COALESCE(v.unresolved_violations, 0) AS unresolved_violations,
                COALESCE(sv.sig_deficiencies, 0) AS sig_deficiencies,
                ROUND(
                    MIN(COALESCE(v.health_violations, 0) * 4.0, 40.0)
                    + MIN(COALESCE(v.unresolved_violations, 0) * 5.0, 25.0)
                    + MIN(COALESCE(sv.sig_deficiencies, 0) * 7.5, 15.0)
                    + (COALESCE(s.avg_svi_overall, 0) * 20.0),
                    2
                ) AS risk_score
            FROM dim_water_systems w
            LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
            LEFT JOIN sys_viol v ON w.pwsid = v.pwsid
            LEFT JOIN sys_visits sv ON w.pwsid = sv.pwsid
            WHERE {where_sql} AND w.population_served_count >= 500
            ORDER BY risk_score DESC, w.population_served_count DESC
            LIMIT 20
        """
        priority = [dict(r) for r in conn.execute(priority_sql, params).fetchall()]

    return jsonify({
        "kpis": kpis,
        "trend": trend,
        "svi_data": svi_data,
        "contaminants": contaminants,
        "top_states": top_states,
        "priority": priority,
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
