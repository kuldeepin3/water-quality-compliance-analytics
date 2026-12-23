-- ============================================================================
-- Phase 3: SQLite Star Schema DDL for Drinking Water Compliance Analytics
-- ============================================================================
-- Grain & Integrity Rules:
--   dim_water_systems : 1 row per Active Community Water System (PWSID)
--   dim_county_svi    : 1 row per U.S. County (FIPS), CDC SVI 2022 (-999 -> NULL)
--   dim_pws_svi       : 1 row per PWSID (rolled up from bridge_pws_county to prevent 1:N inflation)
--   dim_ref_codes     : Lookup descriptions for violation, contaminant & enforcement codes
--   fact_violations   : 1 row per unique VIOLATION_ID (>= 2021-01-01, Active CWS)
--   fact_enforcement  : 1 row per VIOLATION_ID x ENFORCEMENT_ID
--   fact_site_visits  : 1 row per VISIT_ID (>= 2021-01-01, Active CWS)
-- ============================================================================

DROP TABLE IF EXISTS fact_enforcement;
DROP TABLE IF EXISTS fact_violations;
DROP TABLE IF EXISTS fact_site_visits;
DROP TABLE IF EXISTS bridge_pws_county;
DROP TABLE IF EXISTS dim_pws_svi;
DROP TABLE IF EXISTS dim_county_svi;
DROP TABLE IF EXISTS dim_water_systems;
DROP TABLE IF EXISTS dim_ref_codes;

CREATE TABLE dim_water_systems (
    pwsid TEXT PRIMARY KEY,
    pws_name TEXT,
    primacy_agency_code TEXT,
    epa_region TEXT,
    pws_activity_code TEXT,
    pws_type_code TEXT,
    gw_sw_code TEXT,
    owner_type_code TEXT,
    population_served_count INTEGER,
    pop_size_tier TEXT,
    service_connections_count INTEGER,
    primacy_type TEXT,
    primary_source_code TEXT,
    is_grant_eligible_ind TEXT,
    is_wholesaler_ind TEXT,
    city_name TEXT,
    zip_code TEXT,
    state_code TEXT,
    outstanding_performer TEXT,
    source_water_protection_code TEXT,
    first_reported_date TEXT
);

CREATE TABLE dim_county_svi (
    county_fips TEXT PRIMARY KEY,
    state_name TEXT,
    state_abbr TEXT,
    county_name TEXT,
    e_totpop INTEGER,
    ep_pov150 REAL,
    ep_unemp REAL,
    ep_nohsdp REAL,
    ep_uninsur REAL,
    rpl_theme1_socioeconomic REAL,
    rpl_theme2_household REAL,
    rpl_theme3_minority REAL,
    rpl_theme4_housing_trans REAL,
    rpl_themes_overall REAL,
    svi_tier TEXT
);

CREATE TABLE bridge_pws_county (
    pwsid TEXT,
    state_code TEXT,
    county_served TEXT,
    county_fips TEXT,
    PRIMARY KEY (pwsid, county_fips)
);

CREATE TABLE dim_pws_svi (
    pwsid TEXT PRIMARY KEY,
    counties_served_cnt INTEGER,
    primary_county_fips TEXT,
    avg_svi_overall REAL,
    max_svi_overall REAL,
    avg_svi_socioeconomic REAL,
    avg_svi_housing_trans REAL,
    svi_tier TEXT
);

CREATE TABLE dim_ref_codes (
    value_type TEXT,
    value_code TEXT,
    value_description TEXT,
    PRIMARY KEY (value_type, value_code)
);

CREATE TABLE fact_violations (
    violation_id TEXT PRIMARY KEY,
    pwsid TEXT NOT NULL,
    facility_id TEXT,
    non_compl_per_begin_date TEXT,
    non_compl_per_end_date TEXT,
    viol_year INTEGER,
    viol_quarter TEXT,
    violation_code TEXT,
    violation_category_code TEXT,
    is_health_based_ind TEXT,
    contaminant_code TEXT,
    viol_measure REAL,
    unit_of_measure TEXT,
    federal_mcl TEXT,
    is_major_viol_ind TEXT,
    calculated_rtc_date TEXT,
    days_to_rtc REAL,
    violation_status TEXT,
    public_notification_tier TEXT,
    rule_code TEXT,
    rule_group_code TEXT,
    rule_family_code TEXT,
    FOREIGN KEY (pwsid) REFERENCES dim_water_systems(pwsid)
);

CREATE TABLE fact_enforcement (
    pwsid TEXT NOT NULL,
    violation_id TEXT NOT NULL,
    enforcement_id TEXT NOT NULL,
    enforcement_date TEXT,
    enforcement_action_type_code TEXT,
    enf_action_category TEXT,
    PRIMARY KEY (violation_id, enforcement_id),
    FOREIGN KEY (violation_id) REFERENCES fact_violations(violation_id)
);

CREATE TABLE fact_site_visits (
    visit_id TEXT NOT NULL,
    pwsid TEXT NOT NULL,
    visit_date TEXT,
    visit_year INTEGER,
    agency_type_code TEXT,
    visit_reason_code TEXT,
    management_ops_eval_code TEXT,
    source_water_eval_code TEXT,
    treatment_eval_code TEXT,
    distribution_eval_code TEXT,
    financial_eval_code TEXT,
    compliance_eval_code TEXT,
    has_significant_deficiency INTEGER,
    PRIMARY KEY (pwsid, visit_id),
    FOREIGN KEY (pwsid) REFERENCES dim_water_systems(pwsid)
);

CREATE INDEX idx_viol_pwsid ON fact_violations(pwsid);
CREATE INDEX idx_viol_year ON fact_violations(viol_year);
CREATE INDEX idx_viol_health ON fact_violations(is_health_based_ind);
CREATE INDEX idx_enf_pwsid ON fact_enforcement(pwsid);
CREATE INDEX idx_visits_pwsid ON fact_site_visits(pwsid);
