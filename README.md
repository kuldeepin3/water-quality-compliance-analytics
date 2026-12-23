# U.S. Drinking Water Quality Violations & Compliance Risk Analytics

An end-to-end Data Analytics & Analytics Engineering project analyzing **49,342 active Community Water Systems** serving **331.9M U.S. residents** (2021–2026 YTD) by integrating **EPA SDWIS** regulatory data with the **CDC/ATSDR Social Vulnerability Index (SVI 2022)**.

## Architecture
```mermaid
flowchart LR
    A["EPA ECHO SDWIS (4.15 GB CSVs)"] --> B["Python Chunked ETL (src/01-03)"]
    C["CDC SVI 2022 (3,144 Counties)"] --> B
    B --> D["SQLite Star Schema (water_quality.db)"]
    D --> E["SQL Analytics: CTEs & Window Functions"]
    D --> F["Python Stats: SciPy & Matplotlib"]
    E --> G["Excel Cross-Check Workbook"]
    D --> H["Power BI Star Schema & DAX"]
```

## Key Findings (Measured Results)
- **Scale & Health Risk:** Out of **245,613** unique violations (2021–Sept 2026), **27,508 (11.2%)** are health-based (`MCL`, `TT`, `MRDL`) and **18,064 (7.35%)** remain unresolved (`218.5` avg days to Return to Compliance).
- **Environmental Equity Disparity:** Systems in **High-SVI counties** have **2.07x higher odds** of health-based violations than Low-SVI counties (**18.98% vs. 10.18%**, Chi-Square $p = 5.26 \times 10^{-91}$).
- **Inspection Early-Warning Signal:** Significant deficiencies during site visits carry **2.59x higher odds** of health-based violations (**24.5% vs. 11.1%**, $p = 1.16 \times 10^{-283}$).
- **Top Contaminant Drivers:** Disinfection Byproducts (**TTHM** 23.74% + **HAA5** 10.08% = **33.82%**), **Groundwater Rule** (12.90%), **Lead & Copper Rule Revisions** (8.98%), and **Arsenic** (6.95%).

## Repository Structure
```text
water-quality-compliance-analytics/
├── data/
│   ├── raw/                  # EPA SDWIS ZIP/CSVs & CDC SVI 2022 (gitignored)
│   └── processed/            # SQLite DB, cleaned CSVs & sql_outputs/
├── src/                      # Chunked ingestion, audit, warehouse, SQL & stats scripts
├── sql/                      # 01_schema.sql & 02_analytical_queries.sql
├── dashboards/               # Excel cross-check (.xlsx) & Power BI DAX spec
├── docs/                     # Proposal, Data Dictionary, Final Report, Figures, Interview Prep
├── requirements.txt
└── README.md
```

## How to Reproduce
1. Install dependencies: `pip install -r requirements.txt`
2. Place EPA `SDWA_latest_downloads.zip` contents in `data/raw/sdwis/` and CDC `svi_2022_county.csv` in `data/raw/`.
3. Run the pipeline in order:
   ```bash
   python src/01_audit_and_ingest_sdwis.py
   python src/02_data_quality_audit.py
   python src/03_build_sqlite_warehouse.py
   python src/04_run_sql_analytics.py
   python src/05_eda_and_statistics.py
   ```
