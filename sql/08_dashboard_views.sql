-- Final Power BI-facing views and ranked procurement action queue.

DROP VIEW IF EXISTS vw_strategic_supplier_matrix;
DROP VIEW IF EXISTS vw_dashboard_overview;
DROP VIEW IF EXISTS vw_action_queue;
DROP VIEW IF EXISTS vw_top_3_procurement_actions;

CREATE VIEW vw_strategic_supplier_matrix AS
WITH supplier_spend AS (
    SELECT
        p.supplier_id,
        l.component_id,
        SUM(l.received_quantity * l.unit_price) AS modeled_spend
    FROM fact_purchase_order p
    JOIN fact_po_line l ON l.po_id = p.po_id
    WHERE p.po_status = 'Received'
    GROUP BY p.supplier_id, l.component_id
),
importance AS (
    SELECT
        x.supplier_id,
        SUM(x.modeled_spend) AS modeled_spend,
        SUM(x.modeled_spend * c.strategic_importance_score * 20.0)
            / NULLIF(SUM(x.modeled_spend), 0) AS strategic_importance_score
    FROM supplier_spend x
    JOIN dim_component c ON c.component_id = x.component_id
    GROUP BY x.supplier_id
),
dependency AS (
    SELECT
        supplier_id,
        MAX(supplier_share) * 100.0 AS maximum_component_share_score,
        COUNT(DISTINCT scenario_country_id) AS scenario_country_count
    FROM bridge_supplier_component
    GROUP BY supplier_id
),
matrix AS (
    SELECT
        p.supplier_id,
        p.supplier_name,
        i.modeled_spend,
        i.strategic_importance_score,
        p.supplier_performance_score,
        d.maximum_component_share_score,
        d.scenario_country_count,
        (100.0 - p.supplier_performance_score) * 0.60 +
        d.maximum_component_share_score * 0.25 +
        (100.0 / d.scenario_country_count) * 0.15 AS supplier_risk_score
    FROM vw_supplier_performance p
    JOIN importance i ON i.supplier_id = p.supplier_id
    JOIN dependency d ON d.supplier_id = p.supplier_id
)
SELECT
    supplier_id,
    supplier_name,
    ROUND(modeled_spend, 2) AS modeled_spend,
    ROUND(strategic_importance_score, 1) AS strategic_importance_score,
    ROUND(supplier_performance_score, 1) AS supplier_performance_score,
    ROUND(supplier_risk_score, 1) AS supplier_risk_score,
    ROUND(maximum_component_share_score, 1) AS maximum_component_share_score,
    scenario_country_count,
    CASE
        WHEN strategic_importance_score >= 70 AND supplier_risk_score >= 50 THEN 'Diversify Urgently'
        WHEN strategic_importance_score >= 70 AND supplier_risk_score < 50 THEN 'Protect'
        WHEN strategic_importance_score < 70 AND supplier_risk_score >= 50 THEN 'Replace or Renegotiate'
        ELSE 'Maintain'
    END AS strategic_quadrant
FROM matrix;

CREATE VIEW vw_dashboard_overview AS
SELECT
    (SELECT COUNT(*) FROM dim_supplier) AS public_supplier_count,
    (SELECT COUNT(*) FROM dim_country) AS public_manufacturing_country_count,
    (
        SELECT COUNT(*) FROM vw_strategic_supplier_matrix
        WHERE strategic_quadrant = 'Diversify Urgently'
    ) AS high_risk_strategic_supplier_count,
    (
        SELECT COUNT(*) FROM vw_component_concentration
        WHERE source_status = 'Sole source'
    ) AS sole_source_component_count,
    (
        SELECT COUNT(*) FROM vw_component_concentration
        WHERE source_status = 'Dual source'
    ) AS dual_source_component_count,
    ROUND((
        SELECT COALESCE(SUM(modeled_spend), 0)
        FROM vw_strategic_supplier_matrix
        WHERE strategic_quadrant IN ('Diversify Urgently', 'Replace or Renegotiate')
    ), 2) AS modeled_spend_at_risk,
    ROUND((
        SELECT SUM(inventory_value)
        FROM vw_inventory_working_capital
    ), 2) AS modeled_working_capital,
    ROUND((
        SELECT SUM(CASE WHEN total_price_variance > 0 THEN total_price_variance ELSE 0 END)
        FROM vw_ppv_detail
    ), 2) AS modeled_unfavorable_price_variance;

CREATE VIEW vw_action_queue AS
WITH concentration_actions AS (
    SELECT
        'Concentration' AS action_type,
        c.component_id AS entity_id,
        c.component_subcategory AS entity_name,
        'Diversify modeled supply for ' || c.component_subcategory AS action_title,
        'Strategic importance ' || c.strategic_importance_score ||
            '/5; supplier HHI ' || ROUND(c.supplier_hhi, 0) ||
            '; ' || c.source_status AS action_rationale,
        c.supplier_hhi AS diagnostic_value,
        c.strategic_importance_score * 20.0 * c.supplier_hhi / 10000.0 AS priority_score
    FROM vw_component_concentration c
    WHERE c.strategic_importance_score >= 4
      AND (c.source_status IN ('Sole source', 'Dual source') OR c.supplier_hhi >= 4000)
),
ppv_actions AS (
    SELECT
        'Cost / PPV' AS action_type,
        CAST(p.supplier_id AS TEXT) AS entity_id,
        p.supplier_name || ' - ' || p.component_category AS entity_name,
        'Renegotiate unfavorable modeled PPV' AS action_title,
        'Modeled unfavorable variance $' || printf('%,.0f', p.total_price_variance) ||
            '; PPV ' || printf('%.1f%%', p.purchase_price_variance_pct * 100.0) AS action_rationale,
        p.total_price_variance AS diagnostic_value,
        MIN(
            100.0,
            MAX(
                0.0,
                p.purchase_price_variance_pct * 600.0 +
                p.total_price_variance / 5000000.0 * 10.0
            )
        ) AS priority_score
    FROM vw_ppv_by_supplier_category p
    WHERE p.total_price_variance > 0
),
inventory_actions AS (
    SELECT
        'Inventory' AS action_type,
        i.component_id AS entity_id,
        i.component_subcategory AS entity_name,
        CASE
            WHEN i.shortage_risk_warehouse_count > 0
                THEN 'Add targeted inventory protection'
            ELSE 'Reduce modeled excess working capital'
        END AS action_title,
        'Inventory $' || printf('%,.0f', i.inventory_value) ||
            '; weighted DOS ' || printf('%.1f', i.weighted_days_of_supply) ||
            '; shortage sites ' || i.shortage_risk_warehouse_count ||
            '; excess sites ' || i.excess_warehouse_count AS action_rationale,
        i.inventory_value AS diagnostic_value,
        MIN(
            100.0,
            i.strategic_importance_score * 12.0 +
            i.shortage_risk_warehouse_count * 10.0 +
            i.excess_warehouse_count * 5.0
        ) AS priority_score
    FROM vw_inventory_working_capital i
    WHERE i.shortage_risk_warehouse_count > 0
       OR i.excess_warehouse_count > 0
),
combined AS (
    SELECT * FROM concentration_actions
    UNION ALL
    SELECT * FROM ppv_actions
    UNION ALL
    SELECT * FROM inventory_actions
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY priority_score DESC, diagnostic_value DESC
    ) AS action_rank,
    action_type,
    entity_id,
    entity_name,
    action_title,
    action_rationale,
    ROUND(diagnostic_value, 2) AS diagnostic_value,
    ROUND(priority_score, 1) AS priority_score,
    1 AS modeled_flag
FROM combined;

-- The priority-action view deliberately carries one action from each headline
-- diagnostic in the requested order: cost, concentration, working capital.
CREATE VIEW vw_top_3_procurement_actions AS
WITH themed AS (
    SELECT
        q.*,
        ROW_NUMBER() OVER (
            PARTITION BY q.action_type
            ORDER BY q.priority_score DESC, q.diagnostic_value DESC
        ) AS theme_rank
    FROM vw_action_queue q
)
SELECT
    CASE action_type
        WHEN 'Cost / PPV' THEN 1
        WHEN 'Concentration' THEN 2
        WHEN 'Inventory' THEN 3
    END AS action_rank,
    action_type,
    entity_id,
    entity_name,
    action_title,
    action_rationale,
    diagnostic_value,
    priority_score,
    modeled_flag
FROM themed
WHERE theme_rank = 1
ORDER BY action_rank;
