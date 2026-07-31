-- Transparent supplier performance score.
-- Weights: on-time 25%, lead-time consistency 15%, price adherence 25%,
-- fill rate 20%, quality 15%. Individual components remain visible.

DROP VIEW IF EXISTS vw_supplier_performance;

CREATE VIEW vw_supplier_performance AS
WITH received AS (
    SELECT
        p.supplier_id,
        p.po_id,
        JULIANDAY(p.actual_delivery_date) - JULIANDAY(p.order_date) AS actual_lead_days,
        CASE WHEN DATE(p.actual_delivery_date) <= DATE(p.expected_delivery_date) THEN 1.0 ELSE 0.0 END AS on_time_flag,
        l.ordered_quantity,
        l.received_quantity,
        l.received_quantity * l.unit_price AS actual_spend,
        l.received_quantity * l.contracted_unit_cost AS contracted_spend
    FROM fact_purchase_order p
    JOIN fact_po_line l ON l.po_id = p.po_id
    WHERE p.po_status = 'Received'
),
lead_average AS (
    SELECT supplier_id, AVG(actual_lead_days) AS avg_lead_days
    FROM received
    GROUP BY supplier_id
),
po_metrics AS (
    SELECT
        r.supplier_id,
        COUNT(DISTINCT r.po_id) AS received_po_count,
        AVG(r.on_time_flag) AS on_time_rate,
        AVG(r.actual_lead_days) AS avg_lead_days,
        AVG(ABS(r.actual_lead_days - a.avg_lead_days)) AS lead_time_variability_days,
        SUM(r.received_quantity) * 1.0 / NULLIF(SUM(r.ordered_quantity), 0) AS po_fill_rate,
        (SUM(r.actual_spend) - SUM(r.contracted_spend))
            / NULLIF(SUM(r.contracted_spend), 0) AS purchase_price_variance_pct,
        SUM(r.actual_spend) - SUM(r.contracted_spend) AS purchase_price_variance_value
    FROM received r
    JOIN lead_average a ON a.supplier_id = r.supplier_id
    GROUP BY r.supplier_id
),
quality AS (
    SELECT
        supplier_id,
        AVG(defect_rate) AS defect_rate,
        AVG(rejection_rate) AS rejection_rate,
        AVG(fill_rate) AS quality_reported_fill_rate
    FROM fact_supplier_quality
    GROUP BY supplier_id
),
components AS (
    SELECT
        p.supplier_id,
        p.received_po_count,
        p.on_time_rate,
        p.avg_lead_days,
        p.lead_time_variability_days,
        p.po_fill_rate,
        p.purchase_price_variance_pct,
        p.purchase_price_variance_value,
        q.defect_rate,
        q.rejection_rate,
        q.quality_reported_fill_rate,
        MAX(0.0, MIN(100.0, p.on_time_rate * 100.0)) AS on_time_score,
        MAX(0.0, MIN(100.0, 100.0 - p.lead_time_variability_days * 7.0)) AS lead_time_consistency_score,
        MAX(0.0, MIN(100.0, 100.0 - ABS(p.purchase_price_variance_pct) * 600.0)) AS price_adherence_score,
        MAX(0.0, MIN(100.0, ((p.po_fill_rate + q.quality_reported_fill_rate) / 2.0) * 100.0)) AS fill_rate_score,
        MAX(0.0, MIN(100.0, 100.0 - q.defect_rate * 1200.0 - q.rejection_rate * 800.0)) AS quality_score
    FROM po_metrics p
    JOIN quality q ON q.supplier_id = p.supplier_id
)
SELECT
    c.supplier_id,
    s.supplier_name,
    c.received_po_count,
    ROUND(c.on_time_rate, 4) AS on_time_rate,
    ROUND(c.avg_lead_days, 2) AS avg_lead_days,
    ROUND(c.lead_time_variability_days, 2) AS lead_time_variability_days,
    ROUND(c.po_fill_rate, 4) AS po_fill_rate,
    ROUND(c.quality_reported_fill_rate, 4) AS quality_reported_fill_rate,
    ROUND(c.defect_rate, 4) AS defect_rate,
    ROUND(c.rejection_rate, 4) AS rejection_rate,
    ROUND(c.purchase_price_variance_pct, 4) AS purchase_price_variance_pct,
    ROUND(c.purchase_price_variance_value, 2) AS purchase_price_variance_value,
    ROUND(c.on_time_score, 1) AS on_time_score,
    ROUND(c.lead_time_consistency_score, 1) AS lead_time_consistency_score,
    ROUND(c.price_adherence_score, 1) AS price_adherence_score,
    ROUND(c.fill_rate_score, 1) AS fill_rate_score,
    ROUND(c.quality_score, 1) AS quality_score,
    ROUND(
        c.on_time_score * 0.25 +
        c.lead_time_consistency_score * 0.15 +
        c.price_adherence_score * 0.25 +
        c.fill_rate_score * 0.20 +
        c.quality_score * 0.15,
        1
    ) AS supplier_performance_score
FROM components c
JOIN dim_supplier s ON s.supplier_id = c.supplier_id;
