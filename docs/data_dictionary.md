# Data Dictionary

The field-level provenance companion is `source_registry.csv`. Types below are
logical SQLite types.

## Public and derived dimensions

### `dim_supplier`

| Field | Type | Definition |
|---|---|---|
| `supplier_id` | INTEGER | Derived surrogate key |
| `supplier_name` | TEXT | Supplier name published by Apple |
| `clean_energy_program_flag` | INTEGER | 1 when Apple's FY2023 clean-energy symbol is present |
| `source_page` | INTEGER | FY2023 supplier-list PDF page |
| `source_type` | TEXT | Always `public_apple` |

### `dim_country`

| Field | Type | Definition |
|---|---|---|
| `country_id` | INTEGER | Derived surrogate key |
| `country_name` | TEXT | Normalized published manufacturing country/territory |
| `macro_region` | TEXT | Analyst-assigned geographic grouping |
| `source_type` | TEXT | Always `derived` |

### `dim_supplier_location`

| Field | Type | Definition |
|---|---|---|
| `supplier_location_id` | INTEGER | Derived surrogate key |
| `supplier_id` | INTEGER | FK to public supplier |
| `country_id` | INTEGER | FK to normalized country |
| `state_province_region` | TEXT | Published location token |
| `source_country_label` | TEXT | Exact published country label |
| `manufacturing_region` | TEXT | Derived macro region |
| `source_page` | INTEGER | Source PDF page |
| `source_type` | TEXT | Always `public_apple` |

## Modeled dimensions and bridge

### `dim_component`

| Field | Type | Definition |
|---|---|---|
| `component_id` | TEXT | Scenario component key |
| `component_category` | TEXT | Procurement category |
| `component_subcategory` | TEXT | Scenario component |
| `strategic_importance_score` | INTEGER | 1-5 scenario importance |
| `criticality_class` | TEXT | Critical, High, Medium, or Low |
| `annual_demand_units` | INTEGER | Modeled annual volume |
| `modeled_flag` | INTEGER | Always 1 |

### `dim_warehouse`

| Field | Type | Definition |
|---|---|---|
| `warehouse_id` | TEXT | Modeled warehouse key |
| `country` | TEXT | Scenario warehouse country |
| `region` | TEXT | Scenario macro region |
| `modeled_flag` | INTEGER | Always 1 |

### `bridge_supplier_component`

| Field | Type | Definition |
|---|---|---|
| `supplier_id` | INTEGER | Public supplier used in a modeled relationship |
| `component_id` | TEXT | Modeled component |
| `supplier_share` | REAL | Scenario component share; sums to 1 per component |
| `scenario_country_id` | INTEGER | Modeled use of one published supplier country |
| `modeled_flag` | INTEGER | Always 1 |

### `dim_contract`

| Field | Type | Definition |
|---|---|---|
| `contract_id` | TEXT | Modeled contract key |
| `supplier_id` | INTEGER | Supplier in modeled assignment |
| `component_id` | TEXT | Contracted component |
| `contract_start` / `contract_end` | TEXT | ISO scenario dates |
| `contracted_unit_cost` | REAL | Modeled unit cost |
| `modeled_flag` | INTEGER | Always 1 |

## Modeled facts

### `fact_purchase_order`

| Field | Type | Definition |
|---|---|---|
| `po_id` | TEXT | Modeled PO key |
| `supplier_id` | INTEGER | Modeled PO supplier |
| `order_date` | TEXT | ISO order date |
| `expected_delivery_date` | TEXT | ISO promised date |
| `actual_delivery_date` | TEXT | ISO receipt date; null unless received |
| `po_status` | TEXT | Received, Open, or Cancelled |
| `modeled_flag` | INTEGER | Always 1 |

### `fact_po_line`

| Field | Type | Definition |
|---|---|---|
| `po_line_id` | TEXT | Modeled line key |
| `po_id` | TEXT | FK to purchase order |
| `component_id` | TEXT | Modeled ordered component |
| `ordered_quantity` | INTEGER | Scenario ordered units |
| `received_quantity` | INTEGER | Scenario received units |
| `unit_price` | REAL | Modeled actual unit price |
| `contracted_unit_cost` | REAL | Copied modeled contract benchmark |
| `modeled_flag` | INTEGER | Always 1 |

### `fact_invoice`

| Field | Type | Definition |
|---|---|---|
| `invoice_id` | TEXT | Modeled invoice key |
| `po_id` | TEXT | Related modeled PO |
| `supplier_id` | INTEGER | Modeled invoice supplier |
| `invoice_date` | TEXT | ISO invoice date |
| `invoice_amount` | REAL | Modeled invoice value |
| `payment_status` | TEXT | Paid, Pending, or Disputed |
| `duplicate_invoice_flag` | INTEGER | Intentional exception marker |
| `modeled_flag` | INTEGER | Always 1 |

### `fact_inventory_snapshot`

| Field | Type | Definition |
|---|---|---|
| `snapshot_date` | TEXT | Month-end date |
| `warehouse_id` | TEXT | Modeled warehouse |
| `component_id` | TEXT | Modeled component |
| `on_hand_units` | INTEGER | Scenario stock units |
| `inventory_value` | REAL | Modeled working capital |
| `days_of_supply` | REAL | Scenario days of supply |
| `modeled_flag` | INTEGER | Always 1 |

### `fact_supplier_quality`

| Field | Type | Definition |
|---|---|---|
| `supplier_id` | INTEGER | Supplier used in the modeled layer |
| `period` | TEXT | Scenario quarter |
| `defect_rate` | REAL | Modeled defect rate |
| `rejection_rate` | REAL | Modeled rejection rate |
| `fill_rate` | REAL | Modeled quality-reported fill rate |
| `modeled_flag` | INTEGER | Always 1 |

## Analytical views

| View | Purpose |
|---|---|
| `vw_data_quality_results` | Control status and issue counts |
| `vw_supplier_performance` | Component metrics and weighted score |
| `vw_component_concentration` | Source status, supplier HHI, country HHI |
| `vw_category_concentration` | Spend-based category concentration |
| `vw_supplier_criticality` | Critical-component support by supplier |
| `vw_public_geographic_exposure` | Public supplier/location country counts |
| `vw_modeled_component_geography` | Explicit scenario component-country exposure |
| `vw_ppv_detail` | Modeled line-level spend and PPV |
| `vw_ppv_by_supplier_category` | Ranked supplier/category PPV |
| `vw_ppv_monthly` | Monthly, prior-month, and rolling PPV |
| `vw_inventory_detail` | Latest warehouse-component status |
| `vw_inventory_working_capital` | Component working-capital diagnostic |
| `vw_inventory_monthly` | Monthly inventory trend |
| `vw_strategic_supplier_matrix` | Risk, importance, and quadrant |
| `vw_dashboard_overview` | Single-row KPI export |
| `vw_action_queue` | All ranked exceptions |
| `vw_top_3_procurement_actions` | One prioritized action per headline theme |
