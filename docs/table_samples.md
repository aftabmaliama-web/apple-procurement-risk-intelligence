# Sample Rows from Every Base Table

Public Apple facts and modeled scenario tables are shown separately.

## `dim_supplier` (public Apple)

| supplier_id | supplier_name | clean_energy_program_flag | source_page | source_type |
| --- | --- | --- | --- | --- |
| 1 | 3M | 1 | 2 | public_apple |
| 2 | AAC Acoustic Technologies Holdings Incorporated | 1 | 2 | public_apple |
| 3 | Advanced Semiconductor Engineering Technology Holding Co., Ltd. | 1 | 2 | public_apple |

## `dim_country` (public Apple)

| country_id | country_name | macro_region | source_type |
| --- | --- | --- | --- |
| 1 | Austria | Europe | derived |
| 2 | Belgium | Europe | derived |
| 3 | Cambodia | Southeast Asia | derived |

## `dim_supplier_location` (public Apple)

| supplier_location_id | supplier_id | country_id | state_province_region | source_country_label | manufacturing_region | source_page | source_type |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | 4 | Guangdong | China mainland | East Asia | 2 | public_apple |
| 2 | 1 | 4 | Jiangsu | China mainland | East Asia | 2 | public_apple |
| 3 | 1 | 4 | Shanghai | China mainland | East Asia | 2 | public_apple |

## `dim_component` (modeled)

| component_id | component_category | component_subcategory | strategic_importance_score | criticality_class | annual_demand_units | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- |
| CMP001 | Semiconductors | System-on-chip | 5 | Critical | 24000000 | 1 |
| CMP002 | Semiconductors | NAND flash | 5 | Critical | 30000000 | 1 |
| CMP003 | Semiconductors | DRAM | 5 | Critical | 30000000 | 1 |

## `dim_warehouse` (modeled)

| warehouse_id | country | region | modeled_flag |
| --- | --- | --- | --- |
| WH001 | United States | Americas | 1 |
| WH002 | Netherlands | Europe | 1 |
| WH003 | Singapore | Southeast Asia | 1 |

## `bridge_supplier_component` (modeled)

| supplier_id | component_id | supplier_share | scenario_country_id | modeled_flag |
| --- | --- | --- | --- | --- |
| 127 | CMP001 | 1.0 | 27 | 1 |
| 178 | CMP002 | 0.616843 | 15 | 1 |
| 93 | CMP002 | 0.383157 | 14 | 1 |

## `dim_contract` (modeled)

| contract_id | supplier_id | component_id | contract_start | contract_end | contracted_unit_cost | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- |
| CTR0001 | 127 | CMP001 | 2024-09-01 | 2025-12-31 | 116.7109 | 1 |
| CTR0002 | 178 | CMP002 | 2024-09-01 | 2025-12-31 | 27.5786 | 1 |
| CTR0003 | 93 | CMP002 | 2024-09-01 | 2025-12-31 | 27.1171 | 1 |

## `fact_purchase_order` (modeled)

| po_id | supplier_id | order_date | expected_delivery_date | actual_delivery_date | po_status | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- |
| PO000001 | 127 | 2024-10-14 | 2024-12-08 | 2024-12-12 | Received | 1 |
| PO000002 | 127 | 2024-10-18 | 2024-12-16 | 2024-12-17 | Received | 1 |
| PO000003 | 127 | 2024-10-13 | 2024-12-05 | 2024-12-05 | Received | 1 |

## `fact_po_line` (modeled)

| po_line_id | po_id | component_id | ordered_quantity | received_quantity | unit_price | contracted_unit_cost | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| POL000001 | PO000001 | CMP001 | 198900 | 189003 | 119.9306 | 116.7109 | 1 |
| POL000002 | PO000002 | CMP001 | 248800 | 237877 | 124.2835 | 116.7109 | 1 |
| POL000003 | PO000003 | CMP001 | 218200 | 212617 | 116.5337 | 116.7109 | 1 |

## `fact_invoice` (modeled)

| invoice_id | po_id | supplier_id | invoice_date | invoice_amount | payment_status | duplicate_invoice_flag | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| INV000001 | PO000001 | 127 | 2024-12-13 | 22667243.19 | Paid | 0 | 1 |
| INV000002 | PO000002 | 127 | 2024-12-19 | 29564186.13 | Paid | 0 | 1 |
| INV000003 | PO000003 | 127 | 2024-12-10 | 24777045.69 | Paid | 0 | 1 |

## `fact_inventory_snapshot` (modeled)

| snapshot_date | warehouse_id | component_id | on_hand_units | inventory_value | days_of_supply | modeled_flag |
| --- | --- | --- | --- | --- | --- | --- |
| 2024-10-31 | WH001 | CMP001 | 186521 | 21769033.78 | 11.82 | 1 |
| 2024-10-31 | WH002 | CMP001 | 253196 | 29550733.04 | 27.5 | 1 |
| 2024-10-31 | WH003 | CMP001 | 244534 | 28539783.22 | 19.57 | 1 |

## `fact_supplier_quality` (modeled)

| supplier_id | period | defect_rate | rejection_rate | fill_rate | modeled_flag |
| --- | --- | --- | --- | --- | --- |
| 1 | 2024-Q4 | 0.01614 | 0.00872 | 0.97694 | 1 |
| 1 | 2025-Q1 | 0.02554 | 0.01461 | 0.99178 | 1 |
| 1 | 2025-Q2 | 0.02353 | 0.01189 | 0.98895 | 1 |
