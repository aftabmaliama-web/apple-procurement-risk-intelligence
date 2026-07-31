# Power BI Dashboard Specification

## Build status

A `.pbix` is not created because Power BI authoring is not available in this
environment. No `.pbix` file is supplied. CSV tables, model relationships, DAX,
page layouts, and a rendered dashboard image are provided.

## Import model

Import the files under `data/powerbi_exports/`. Prefer the normalized base
tables for interactive analysis and use the `vw_*` exports for validated
scorecards and exception tables.

Recommended relationships:

| From | To | Cardinality | Filter direction |
|---|---|---|---|
| `dim_supplier[supplier_id]` | `dim_supplier_location[supplier_id]` | 1:* | Single |
| `dim_country[country_id]` | `dim_supplier_location[country_id]` | 1:* | Single |
| `dim_supplier[supplier_id]` | `bridge_supplier_component[supplier_id]` | 1:* | Single |
| `dim_component[component_id]` | `bridge_supplier_component[component_id]` | 1:* | Single |
| `dim_supplier[supplier_id]` | `fact_purchase_order[supplier_id]` | 1:* | Single |
| `fact_purchase_order[po_id]` | `fact_po_line[po_id]` | 1:* | Single |
| `dim_component[component_id]` | `fact_po_line[component_id]` | 1:* | Single |
| `fact_purchase_order[po_id]` | `fact_invoice[po_id]` | 1:* | Single |
| `dim_warehouse[warehouse_id]` | `fact_inventory_snapshot[warehouse_id]` | 1:* | Single |
| `dim_component[component_id]` | `fact_inventory_snapshot[component_id]` | 1:* | Single |
| `dim_supplier[supplier_id]` | `fact_supplier_quality[supplier_id]` | 1:* | Single |

Avoid activating a second ambiguous supplier path through invoices. Public
geography and modeled component geography should remain visibly labeled.

## DAX measures

```DAX
Public Suppliers =
DISTINCTCOUNT(dim_supplier[supplier_id])

Manufacturing Countries =
DISTINCTCOUNT(dim_country[country_id])

Received Modeled Spend =
CALCULATE(
    SUMX(
        fact_po_line,
        fact_po_line[received_quantity] * fact_po_line[unit_price]
    ),
    fact_purchase_order[po_status] = "Received"
)

Net Modeled PPV =
CALCULATE(
    SUMX(
        fact_po_line,
        fact_po_line[received_quantity] *
        (fact_po_line[unit_price] - fact_po_line[contracted_unit_cost])
    ),
    fact_purchase_order[po_status] = "Received"
)

Unfavorable Modeled PPV =
CALCULATE(
    SUMX(
        FILTER(
            fact_po_line,
            fact_po_line[unit_price] > fact_po_line[contracted_unit_cost]
        ),
        fact_po_line[received_quantity] *
        (fact_po_line[unit_price] - fact_po_line[contracted_unit_cost])
    ),
    fact_purchase_order[po_status] = "Received"
)

Latest Snapshot Date =
MAX(fact_inventory_snapshot[snapshot_date])

Latest Modeled Inventory Value =
VAR LatestDate = [Latest Snapshot Date]
RETURN
CALCULATE(
    SUM(fact_inventory_snapshot[inventory_value]),
    fact_inventory_snapshot[snapshot_date] = LatestDate
)

High-Risk Strategic Suppliers =
CALCULATE(
    DISTINCTCOUNT(vw_strategic_supplier_matrix[supplier_id]),
    vw_strategic_supplier_matrix[strategic_quadrant] = "Diversify Urgently"
)

Sole-Source Components =
CALCULATE(
    DISTINCTCOUNT(vw_component_concentration[component_id]),
    vw_component_concentration[source_status] = "Sole source"
)

Dual-Source Components =
CALCULATE(
    DISTINCTCOUNT(vw_component_concentration[component_id]),
    vw_component_concentration[source_status] = "Dual source"
)

Average Supplier Performance =
AVERAGE(vw_supplier_performance[supplier_performance_score])
```

Format money as `$#,0,,.0M`, HHI as `#,0`, scores as `0.0`, and rates as
`0.0%`.

## Page 1 - Procurement Risk Overview

Question: **Where should procurement focus first?**

- KPI cards: public suppliers, manufacturing countries, high-risk strategic
  suppliers, sole/dual-source components, modeled spend at risk, latest modeled
  inventory.
- Scatter: `supplier_risk_score` on x, `strategic_importance_score` on y,
  bubble size `modeled_spend`, legend `strategic_quadrant`.
- Horizontal bar: public supplier count by country. Subtitle must say
  "supplier presence, not spend."
- Bar/table: highest strategic component HHI.
- Action table: first ten rows from `vw_action_queue`; place the three priority
  actions first using `vw_top_3_procurement_actions`.

## Page 2 - Supplier Performance

Question: **Which scenario suppliers underperform, and why?**

- Supplier scorecard table with composite and all five component scores.
- On-time rate and lead-time variability dot plot.
- PPV by supplier/category horizontal bar; red unfavorable, teal favorable.
- Fill rate vs defect rate scatter.
- Detail tooltip: received PO count, actual lead days, rejection rate, modeled
  spend, and modeled component count.

## Page 3 - Component & Concentration Risk

Question: **Which critical components are hardest to replace?**

- Sorted HHI bar by component; color by strategic importance.
- Source-status matrix with sole/dual/multi-source labels.
- Scenario-country dependency stacked bar from
  `vw_modeled_component_geography`.
- Table: component, supplier count, largest share, supplier HHI, country count,
  country HHI, criticality.
- Keep `vw_public_geographic_exposure` in a separate visual group with a
  "PUBLIC APPLE" header; mark component visuals "MODELED".

## Page 4 - Spend & Working Capital

Question: **Where is modeled cost leakage or stock imbalance tying up cash?**

- Monthly spend and net PPV combination chart.
- Supplier/category unfavorable PPV bar.
- Latest inventory value by category.
- Days-of-supply table with conditional icons for shortage, within band, and
  excess.
- Monthly inventory trend and month-over-month change.

## Slicers

Use supplier, component category, component, country/macro region, month,
criticality, source status, inventory status, and strategic quadrant. Do not
let a public-country slicer imply factual component-country sourcing. Use
separate public and scenario geography slicers.

## Visual design

- Canvas: 16:9, light neutral background.
- Header: charcoal; accent: Apple-like green only for favorable/healthy states.
- Risk: red; warning: amber; modeled data labels: blue-gray.
- Every modeled visual includes a small `MODELED ERP SCENARIO` subtitle.
- Every public visual includes `APPLE FY2023 PUBLISHED SUPPLIER LIST`.
- Use a maximum of six analytical visuals per page plus slicers.

## Validation checklist

- KPI totals reconcile to `vw_dashboard_overview`.
- Top-three actions reconcile to `vw_top_3_procurement_actions`.
- Supplier and country shares sum to 100% within modeled components.
- Public geography counts never use `bridge_supplier_component`.
- Duplicate invoices do not affect PO-line PPV.
- Currency units and modeled/public labels remain visible after filters.
