-- Modeled purchase-price variance at line, supplier/category, and monthly levels.
-- Positive variance is unfavorable; negative variance is favorable.

DROP VIEW IF EXISTS vw_ppv_detail;
DROP VIEW IF EXISTS vw_ppv_by_supplier_category;
DROP VIEW IF EXISTS vw_ppv_monthly;

CREATE VIEW vw_ppv_detail AS
SELECT
    p.po_id,
    l.po_line_id,
    p.order_date,
    SUBSTR(p.order_date, 1, 7) AS order_month,
    p.supplier_id,
    s.supplier_name,
    l.component_id,
    c.component_category,
    c.component_subcategory,
    l.received_quantity,
    ROUND(l.unit_price, 4) AS actual_unit_price,
    ROUND(l.contracted_unit_cost, 4) AS contracted_unit_cost,
    ROUND(l.unit_price - l.contracted_unit_cost, 4) AS price_variance_per_unit,
    ROUND(l.received_quantity * (l.unit_price - l.contracted_unit_cost), 2) AS total_price_variance,
    ROUND(l.received_quantity * l.unit_price, 2) AS modeled_actual_spend,
    CASE
        WHEN l.unit_price > l.contracted_unit_cost THEN 'Unfavorable'
        WHEN l.unit_price < l.contracted_unit_cost THEN 'Favorable'
        ELSE 'On contract'
    END AS variance_direction,
    1 AS modeled_flag
FROM fact_purchase_order p
JOIN fact_po_line l ON l.po_id = p.po_id
JOIN dim_supplier s ON s.supplier_id = p.supplier_id
JOIN dim_component c ON c.component_id = l.component_id
WHERE p.po_status = 'Received';

CREATE VIEW vw_ppv_by_supplier_category AS
SELECT
    supplier_id,
    supplier_name,
    component_category,
    COUNT(DISTINCT po_id) AS received_po_count,
    ROUND(SUM(modeled_actual_spend), 2) AS modeled_actual_spend,
    ROUND(SUM(total_price_variance), 2) AS total_price_variance,
    ROUND(
        SUM(total_price_variance) /
        NULLIF(SUM(received_quantity * contracted_unit_cost), 0),
        4
    ) AS purchase_price_variance_pct,
    RANK() OVER (
        ORDER BY SUM(total_price_variance) DESC
    ) AS unfavorable_variance_rank
FROM vw_ppv_detail
GROUP BY supplier_id, supplier_name, component_category;

CREATE VIEW vw_ppv_monthly AS
WITH monthly AS (
    SELECT
        order_month,
        SUM(modeled_actual_spend) AS modeled_actual_spend,
        SUM(total_price_variance) AS total_price_variance
    FROM vw_ppv_detail
    GROUP BY order_month
)
SELECT
    order_month,
    ROUND(modeled_actual_spend, 2) AS modeled_actual_spend,
    ROUND(total_price_variance, 2) AS total_price_variance,
    ROUND(LAG(total_price_variance) OVER (ORDER BY order_month), 2) AS prior_month_price_variance,
    ROUND(
        total_price_variance -
        LAG(total_price_variance) OVER (ORDER BY order_month),
        2
    ) AS month_over_month_variance_change,
    ROUND(
        SUM(total_price_variance) OVER (
            ORDER BY order_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_3_month_price_variance
FROM monthly;
