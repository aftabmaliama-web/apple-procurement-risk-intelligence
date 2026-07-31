-- Business-facing data-quality checks. PASS rows have zero issues.
-- Intentional duplicate invoices are isolated as an EXPECTED modeled exception.

DROP VIEW IF EXISTS vw_data_quality_results;

CREATE VIEW vw_data_quality_results AS
SELECT
    'duplicate_supplier_names' AS check_name,
    'ERROR' AS severity,
    COUNT(*) AS issue_count,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS check_status
FROM (
    SELECT LOWER(TRIM(supplier_name))
    FROM dim_supplier
    GROUP BY LOWER(TRIM(supplier_name))
    HAVING COUNT(*) > 1
)
UNION ALL
SELECT
    'orphaned_supplier_locations', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM dim_supplier_location l
LEFT JOIN dim_supplier s ON s.supplier_id = l.supplier_id
LEFT JOIN dim_country c ON c.country_id = l.country_id
WHERE s.supplier_id IS NULL OR c.country_id IS NULL
UNION ALL
SELECT
    'orphaned_modeled_supplier_component', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM bridge_supplier_component b
LEFT JOIN dim_supplier s ON s.supplier_id = b.supplier_id
LEFT JOIN dim_component c ON c.component_id = b.component_id
LEFT JOIN dim_country d ON d.country_id = b.scenario_country_id
WHERE s.supplier_id IS NULL OR c.component_id IS NULL OR d.country_id IS NULL
UNION ALL
SELECT
    'orphaned_po_lines', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_po_line l
LEFT JOIN fact_purchase_order p ON p.po_id = l.po_id
LEFT JOIN dim_component c ON c.component_id = l.component_id
WHERE p.po_id IS NULL OR c.component_id IS NULL
UNION ALL
SELECT
    'orphaned_invoices', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_invoice i
LEFT JOIN fact_purchase_order p ON p.po_id = i.po_id
LEFT JOIN dim_supplier s ON s.supplier_id = i.supplier_id
WHERE p.po_id IS NULL OR s.supplier_id IS NULL
UNION ALL
SELECT
    'invalid_contract_dates', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM dim_contract
WHERE DATE(contract_end) < DATE(contract_start)
   OR DATE(contract_start) IS NULL
   OR DATE(contract_end) IS NULL
UNION ALL
SELECT
    'invalid_po_dates', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_purchase_order
WHERE DATE(expected_delivery_date) < DATE(order_date)
   OR (actual_delivery_date IS NOT NULL AND DATE(actual_delivery_date) < DATE(order_date))
   OR (po_status = 'Received' AND actual_delivery_date IS NULL)
   OR (po_status <> 'Received' AND actual_delivery_date IS NOT NULL)
UNION ALL
SELECT
    'invalid_po_quantities', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_po_line
WHERE ordered_quantity <= 0
   OR received_quantity < 0
   OR received_quantity > ordered_quantity
   OR unit_price <= 0
   OR contracted_unit_cost <= 0
UNION ALL
SELECT
    'unflagged_duplicate_invoices', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM (
    SELECT po_id, invoice_amount
    FROM fact_invoice
    GROUP BY po_id, invoice_amount
    HAVING COUNT(*) > 1
       AND SUM(duplicate_invoice_flag) = 0
)
UNION ALL
SELECT
    'intentional_flagged_duplicate_invoices', 'INFO', COUNT(*),
    'EXPECTED'
FROM fact_invoice
WHERE duplicate_invoice_flag = 1
UNION ALL
SELECT
    'missing_supplier_locations', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM dim_supplier s
LEFT JOIN dim_supplier_location l ON l.supplier_id = s.supplier_id
WHERE l.supplier_id IS NULL
UNION ALL
SELECT
    'component_supplier_share_not_100_percent', 'ERROR', COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM (
    SELECT component_id, SUM(supplier_share) AS component_share
    FROM bridge_supplier_component
    GROUP BY component_id
    HAVING ABS(SUM(supplier_share) - 1.0) > 0.0001
)
UNION ALL
SELECT
    'public_modeled_field_contamination', 'ERROR',
    (
        SELECT COUNT(*) FROM dim_supplier WHERE source_type <> 'public_apple'
    ) + (
        SELECT COUNT(*) FROM dim_supplier_location WHERE source_type <> 'public_apple'
    ) + (
        SELECT COUNT(*) FROM dim_component WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM bridge_supplier_component WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM dim_contract WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM fact_purchase_order WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM fact_po_line WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM fact_invoice WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM fact_inventory_snapshot WHERE modeled_flag <> 1
    ) + (
        SELECT COUNT(*) FROM fact_supplier_quality WHERE modeled_flag <> 1
    ) AS issue_count,
    CASE WHEN (
        (SELECT COUNT(*) FROM dim_supplier WHERE source_type <> 'public_apple') +
        (SELECT COUNT(*) FROM dim_supplier_location WHERE source_type <> 'public_apple') +
        (SELECT COUNT(*) FROM dim_component WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM bridge_supplier_component WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM dim_contract WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM fact_purchase_order WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM fact_po_line WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM fact_invoice WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM fact_inventory_snapshot WHERE modeled_flag <> 1) +
        (SELECT COUNT(*) FROM fact_supplier_quality WHERE modeled_flag <> 1)
    ) = 0 THEN 'PASS' ELSE 'FAIL' END;
