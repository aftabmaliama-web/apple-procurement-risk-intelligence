-- Supplier, component, category, and geography concentration diagnostics.
-- HHI is used as a relative scenario measure, not as an Apple policy threshold.

DROP VIEW IF EXISTS vw_component_concentration;
DROP VIEW IF EXISTS vw_category_concentration;
DROP VIEW IF EXISTS vw_supplier_criticality;
DROP VIEW IF EXISTS vw_public_geographic_exposure;
DROP VIEW IF EXISTS vw_modeled_component_geography;

CREATE VIEW vw_component_concentration AS
WITH country_share AS (
    SELECT
        component_id,
        scenario_country_id,
        SUM(supplier_share) AS country_share
    FROM bridge_supplier_component
    GROUP BY component_id, scenario_country_id
),
country_metrics AS (
    SELECT
        component_id,
        COUNT(*) AS scenario_country_count,
        SUM(country_share * country_share) * 10000.0 AS country_hhi
    FROM country_share
    GROUP BY component_id
),
supplier_metrics AS (
    SELECT
        component_id,
        COUNT(*) AS supplier_count,
        MAX(supplier_share) AS largest_supplier_share,
        SUM(supplier_share * supplier_share) * 10000.0 AS supplier_hhi
    FROM bridge_supplier_component
    GROUP BY component_id
)
SELECT
    c.component_id,
    c.component_category,
    c.component_subcategory,
    c.strategic_importance_score,
    c.criticality_class,
    s.supplier_count,
    CASE
        WHEN s.supplier_count = 1 THEN 'Sole source'
        WHEN s.supplier_count = 2 THEN 'Dual source'
        ELSE 'Multi source'
    END AS source_status,
    ROUND(s.largest_supplier_share, 4) AS largest_supplier_share,
    ROUND(s.supplier_hhi, 1) AS supplier_hhi,
    g.scenario_country_count,
    ROUND(g.country_hhi, 1) AS country_hhi,
    CASE
        WHEN c.strategic_importance_score >= 4 AND s.supplier_hhi >= 5000 THEN 'High'
        WHEN c.strategic_importance_score >= 4 OR s.supplier_hhi >= 4000 THEN 'Medium'
        ELSE 'Low'
    END AS concentration_risk_tier
FROM dim_component c
JOIN supplier_metrics s ON s.component_id = c.component_id
JOIN country_metrics g ON g.component_id = c.component_id;

CREATE VIEW vw_category_concentration AS
WITH supplier_spend AS (
    SELECT
        c.component_category,
        p.supplier_id,
        SUM(l.received_quantity * l.unit_price) AS modeled_spend
    FROM fact_purchase_order p
    JOIN fact_po_line l ON l.po_id = p.po_id
    JOIN dim_component c ON c.component_id = l.component_id
    WHERE p.po_status = 'Received'
    GROUP BY c.component_category, p.supplier_id
),
shares AS (
    SELECT
        component_category,
        supplier_id,
        modeled_spend,
        modeled_spend / NULLIF(SUM(modeled_spend) OVER (PARTITION BY component_category), 0) AS supplier_share
    FROM supplier_spend
)
SELECT
    component_category,
    COUNT(*) AS supplier_count,
    ROUND(SUM(modeled_spend), 2) AS modeled_spend,
    ROUND(MAX(supplier_share), 4) AS largest_supplier_share,
    ROUND(SUM(supplier_share * supplier_share) * 10000.0, 1) AS supplier_hhi
FROM shares
GROUP BY component_category;

CREATE VIEW vw_supplier_criticality AS
SELECT
    s.supplier_id,
    s.supplier_name,
    COUNT(*) AS modeled_component_count,
    SUM(CASE WHEN c.criticality_class = 'Critical' THEN 1 ELSE 0 END) AS critical_component_count,
    ROUND(AVG(c.strategic_importance_score), 2) AS avg_strategic_importance,
    ROUND(MAX(b.supplier_share), 4) AS maximum_component_share,
    COUNT(DISTINCT b.scenario_country_id) AS scenario_country_count
FROM bridge_supplier_component b
JOIN dim_supplier s ON s.supplier_id = b.supplier_id
JOIN dim_component c ON c.component_id = b.component_id
GROUP BY s.supplier_id, s.supplier_name;

CREATE VIEW vw_public_geographic_exposure AS
WITH total_suppliers AS (
    SELECT COUNT(*) AS supplier_count FROM dim_supplier
)
SELECT
    c.country_id,
    c.country_name,
    c.macro_region,
    COUNT(DISTINCT l.supplier_id) AS public_supplier_count,
    COUNT(*) AS public_location_count,
    ROUND(COUNT(DISTINCT l.supplier_id) * 1.0 / t.supplier_count, 4) AS share_of_public_suppliers
FROM dim_supplier_location l
JOIN dim_country c ON c.country_id = l.country_id
CROSS JOIN total_suppliers t
GROUP BY c.country_id, c.country_name, c.macro_region, t.supplier_count;

CREATE VIEW vw_modeled_component_geography AS
SELECT
    c.component_id,
    c.component_category,
    c.component_subcategory,
    d.country_name AS scenario_country,
    d.macro_region,
    ROUND(SUM(b.supplier_share), 4) AS scenario_component_share
FROM bridge_supplier_component b
JOIN dim_component c ON c.component_id = b.component_id
JOIN dim_country d ON d.country_id = b.scenario_country_id
GROUP BY
    c.component_id,
    c.component_category,
    c.component_subcategory,
    d.country_name,
    d.macro_region;
