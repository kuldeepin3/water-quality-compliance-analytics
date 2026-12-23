# Dataset Documentation & Data Dictionary

## 1. Source Datasets
1. **U.S. EPA ECHO / SDWIS Drinking Water Bulk Download (`SDWA_latest_downloads.zip`, Snapshot `2026Q3`)**
   - **URL:** [https://echo.epa.gov/tools/data-downloads#dwdownloads](https://echo.epa.gov/tools/data-downloads#dwdownloads)
   - **Data Dictionary:** [https://echo.epa.gov/tools/data-downloads/sdwa-download-summary](https://echo.epa.gov/tools/data-downloads/sdwa-download-summary)
   - **Raw Tables Used:**
     - `SDWA_PUB_WATER_SYSTEMS.csv` (434,757 rows → scoped to 49,342 Active `CWS`)
     - `SDWA_VIOLATIONS_ENFORCEMENT.csv` (15,550,611 rows, 4.15 GB → scoped to 245,613 unique violations & 887,381 enforcement actions `>= 2021-01-01`)
     - `SDWA_SITE_VISITS.csv` (401 MB → scoped to 140,204 visits `>= 2021-01-01`)
     - `SDWA_GEOGRAPHIC_AREAS.csv` + `SDWA_REF_ANSI_AREAS.csv` → 48,562 `PWSID × County FIPS` mappings
     - `SDWA_REF_CODE_VALUES.csv` (2,376 lookup codes)
2. **CDC/ATSDR Social Vulnerability Index (SVI 2022 — U.S. Counties)**
   - **URL:** [https://www.atsdr.cdc.gov/placeandhealth/svi/data_documentation_download.html](https://www.atsdr.cdc.gov/placeandhealth/svi/data_documentation_download.html)
   - **Rows:** 3,144 U.S. counties; `-999` sentinel values converted to `NULL`; rolled up via `bridge_pws_county` to 47,332 unique `PWSID`s in `dim_pws_svi`.

## 2. Warehouse Data Dictionary (`water_quality.db`)

| Table | Column | Type | Description |
| :--- | :--- | :--- | :--- |
| `dim_water_systems` | `pwsid` | TEXT (PK) | 9-char Public Water System ID (2-char state/region + 7 digits) |
| `dim_water_systems` | `gw_sw_code` | TEXT | Primary source water: `GW` (Groundwater) or `SW` (Surface Water) |
| `dim_water_systems` | `owner_type_code` | TEXT | `L` Local Govt, `P` Private, `M` Public/Private, `S` State, `F` Federal, `N` Native American |
| `dim_water_systems` | `population_served_count` | INTEGER | Estimated population served (0 to 8,271,000; median 420) |
| `dim_water_systems` | `pop_size_tier` | TEXT | EPA population tier (`Very Small <=500` through `Very Large >100k`) |
| `fact_violations` | `violation_id` | TEXT (PK) | Unique violation identifier (deduplicated from enforcement rows) |
| `fact_violations` | `is_health_based_ind` | TEXT | `Y` = Health-based (`MCL`, `TT`, `MRDL`); `N` = Monitoring/Reporting |
| `fact_violations` | `violation_status` | TEXT | `Resolved`, `Archived`, `Unaddressed`, `Addressed` |
| `fact_violations` | `days_to_rtc` | REAL | `calculated_rtc_date - non_compl_per_begin_date` in days (`NULL` if unresolved) |
| `fact_site_visits` | `has_significant_deficiency` | INTEGER | `1` if any evaluation column equals `'S'` (Significant Deficiency), else `0` |
| `dim_pws_svi` | `avg_svi_overall` | REAL | Mean CDC SVI `RPL_THEMES` (0.00–1.00) across counties served by the `PWSID` |
| `dim_pws_svi` | `svi_tier` | TEXT | `Low (<0.25)`, `Low-Moderate (0.25-0.50)`, `Moderate-High (0.50-0.75)`, `High (>=0.75)` |
