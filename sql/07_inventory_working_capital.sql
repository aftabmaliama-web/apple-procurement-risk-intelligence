-- Modeled inventory and working-capital diagnostics.
-- Thresholds vary by component criticality and are scenario rules, not Apple policy.

DROP VIEW IF EXISTS vw_inventory_detail;
DROP VIEW IF EXISTS vw_inventory_working_capital;
DROP VIEW IF EXISTS vw_inventory_monthly;

CREATE VIEW vw_inventory_detail AS
WITH latest AS (
    SELECT MAX(snapshot_date) AS snapshot_date
    FROM fact_inventory_snapshot
)
SELECT
    i.snapshot_date,
    i.warehouse_id,
    w.country AS warehouse_country,
    w.region AS warehouse_region,
    i.component_id,
    c.component_category,
    c.component_subcategory,
    c.strategic_importance_score,
    c.criticality_class,
    i.on_hand_units,
    ROUND(i.inventory_value, 2) AS inventory_value,
    ROUND(i.days_of_supply, 1) AS days_of_supply,
    CASE
        WHEN c.criticality_class = 'Critical' AND i.days_of_supply < 20 THEN 'Shortage risk'
        WHEN c.criticality_class = 'High' AND i.days_of_supply < 18 THEN 'Shortage risk'
        WHEN c.criticality_class IN ('Medium', 'Low') AND i.days_of_supply < 15 THEN 'Shortage risk'
        WHEN c.criticality_class = 'Critical' AND i.days_of_supply > 55 THEN 'Excess'
        WHEN c.criticality_class = 'High' AND i.days_of_supply > 65 THEN 'Excess'
        WHEN c.criticality_class IN ('Medium', 'Low') AND i.days_of_supply > 75 THEN 'Excess'
        ELSE 'Within band'
    END AS inventory_status,
    1 AS modeled_flag
FROM fact_inventory_snapshot i
JOIN latest l ON l.snapshot_date = i.snapshot_date
JOIN dim_warehouse w ON w.warehouse_id = i.warehouse_id
JOIN dim_component c ON c.component_id = i.component_id;

CREATE VIEW vw_inventory_working_capital AS
SELECT
    component_category,
    component_id,
    component_subcategory,
    strategic_importance_score,
    criticality_class,
    SUM(on_hand_units) AS on_hand_units,
    ROUND(SUM(inventory_value), 2) AS inventory_value,
    ROUND(
        SUM(days_of_supply * inventory_value) / NULLIF(SUM(inventory_value), 0),
        1
    ) AS weighted_days_of_supply,
    SUM(CASE WHEN inventory_status = 'Excess' THEN 1 ELSE 0 END) AS excess_warehouse_count,
    SUM(CASE WHEN inventory_status = 'Shortage risk' THEN 1 ELSE 0 END) AS shortage_risk_warehouse_count,
    RANK() OVER (ORDER BY SUM(inventory_value) DESC) AS working_capital_rank
FROM vw_inventory_detail
GROUP BY
    component_category,
    component_id,
    component_subcategory,
    strategic_importance_score,
    criticality_class;

CREATE VIEW vw_inventory_monthly AS
WITH monthly AS (
    SELECT
        snapshot_date,
        SUM(inventory_value) AS inventory_value,
        SUM(on_hand_units) AS on_hand_units
    FROM fact_inventory_snapshot
    GROUP BY snapshot_date
)
SELECT
    snapshot_date,
    ROUND(inventory_value, 2) AS inventory_value,
    on_hand_units,
    ROUND(LAG(inventory_value) OVER (ORDER BY snapshot_date), 2) AS prior_month_inventory_value,
    ROUND(
        inventory_value - LAG(inventory_value) OVER (ORDER BY snapshot_date),
        2
    ) AS month_over_month_inventory_change
FROM monthly;
