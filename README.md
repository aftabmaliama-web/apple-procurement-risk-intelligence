# Apple Procurement Risk & Supplier Intelligence

Portfolio procurement analytics case using Apple's published supplier network as
the factual backbone and a reproducible, explicitly modeled ERP layer for SQL
analysis.

> **Data integrity notice:** Supplier names, clean-energy designations, and
> manufacturing locations come from Apple's FY2023 Supplier List. Component
> mappings, supplier shares, contracts, purchase orders, prices, invoices,
> delivery performance, quality, and inventory are **modeled scenario data**.
> They are not Apple internal records and must not be presented as factual Apple
> sourcing relationships.

## 1. Project overview

This project asks where Apple's *observable* supplier network and a modeled
procurement scenario show the greatest concentration, cost, and continuity
risk. It combines PDF extraction, a normalized procurement schema, fixed-seed
ERP data generation, analytical SQL, data-quality controls, Power BI-ready
exports, and a dashboard build specification.

Apple's latest published supplier list remains **FY2023**. The project does not
fabricate a newer supplier master.

## 2. Business question

**Where does Apple's observable supplier network face the greatest procurement
concentration, cost, and continuity risk, and what actions should procurement
prioritize?**

The diagnostic order is:

1. modeled cost and purchase-price variance;
2. modeled supplier/component concentration, supported by public geography;
3. modeled inventory and working-capital exposure.

## 3. Data provenance

| Layer | What it contains | Classification |
|---|---|---|
| Apple public | 187 suppliers, clean-energy flags, and published manufacturing locations | `public_apple` |
| Derived public | Keys, normalized country dimension, macro regions, public geography counts | `derived` |
| Modeled ERP | 18 components, 46 scenario supplier-component assignments, contracts, 1,884 POs/lines, invoices, quality, and inventory | `modeled` |
| Public context | Apple's 2026 supply-chain update, 2025 Form SD, Supplier Code, and FY2025 Form 10-K | `public_apple` / `public_external` |

The field-level registry is in
[`docs/source_registry.csv`](docs/source_registry.csv). The one FY2023 location
row labeled `China` is analytically normalized to `China mainland`; its exact
published label remains in `source_country_label`.

Primary sources:

- [Apple FY2023 Supplier List](https://www.supplychainreports.apple/files/doc_downloads/2024/04/Apple-Supplier-List.pdf)
- [Apple FY2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm)
- [Apple 2025 Form SD](https://www.sec.gov/Archives/edgar/data/320193/000114036126023149/ef20073373_sd.htm)
- [Apple supply-chain and values reports](https://investor.apple.com/our_values/)

## 4. Data architecture

```mermaid
erDiagram
    DIM_SUPPLIER ||--o{ DIM_SUPPLIER_LOCATION : has_public_locations
    DIM_COUNTRY ||--o{ DIM_SUPPLIER_LOCATION : classifies
    DIM_SUPPLIER ||--o{ BRIDGE_SUPPLIER_COMPONENT : scenario_mapping
    DIM_COMPONENT ||--o{ BRIDGE_SUPPLIER_COMPONENT : scenario_mapping
    DIM_COUNTRY ||--o{ BRIDGE_SUPPLIER_COMPONENT : scenario_country
    BRIDGE_SUPPLIER_COMPONENT ||--|| DIM_CONTRACT : priced_by
    DIM_SUPPLIER ||--o{ FACT_PURCHASE_ORDER : receives
    FACT_PURCHASE_ORDER ||--o{ FACT_PO_LINE : contains
    DIM_COMPONENT ||--o{ FACT_PO_LINE : ordered_as
    FACT_PURCHASE_ORDER ||--o{ FACT_INVOICE : billed_by
    DIM_WAREHOUSE ||--o{ FACT_INVENTORY_SNAPSHOT : holds
    DIM_COMPONENT ||--o{ FACT_INVENTORY_SNAPSHOT : stocked_as
    DIM_SUPPLIER ||--o{ FACT_SUPPLIER_QUALITY : measured_by
```

Public geography views never require the modeled component bridge. Component
and category geography views are explicitly scenario outputs.

## 5. Methodology

- PDF table geometry identifies supplier rows and published locations; the
  clean-energy icon bounding box supplies the public flag.
- Component assignments use curated supplier-name pools only to create plausible
  scenarios. They are still modeled, not sourced claims.
- Fixed seed `20260726` makes supplier shares, contract prices, delivery noise,
  invoice behavior, and inventory snapshots reproducible.
- Supplier performance retains each input beside the composite score. Weights:
  on-time 25%, lead-time consistency 15%, price adherence 25%, fill rate 20%,
  and quality 15%.
- Supplier and country HHI use scenario shares and are relative diagnostics, not
  Apple policy thresholds.
- Supplier risk combines performance risk (60%), maximum component dependency
  (25%), and scenario-country concentration (15%).
- Latest inventory flags use scenario bands that vary by criticality.

Full definitions are in [`docs/methodology.md`](docs/methodology.md).

## 6. Key findings

### Observable public network

- The FY2023 list contains **187 suppliers**, **761 state/province-level
  location rows**, and **28 normalized manufacturing countries/territories**.
- **157 suppliers (84.0%)** have at least one published location in China
  mainland. Taiwan has 48, Japan 42, Vietnam 35, South Korea 33, and the United
  States 26. These are supplier-presence counts, **not spend shares or production
  volumes**.
- The source identifies 183 of the listed suppliers with the clean-energy
  program symbol. This flag is not used as a proxy for procurement performance.

### Modeled cost exposure

- The scenario contains **$13.00B** of received modeled spend.
- Gross unfavorable PPV is **$320.1M**, partly offset by **$48.4M** of favorable
  PPV, for **$271.6M net unfavorable variance**.
- The largest modeled supplier/category exposure is Samsung Electronics -
  Semiconductors at **$132.9M unfavorable PPV (4.9%)**. This is a scenario
  diagnostic, not a statement about Apple's actual pricing.

### Modeled concentration and continuity

- The scenario has **one sole-source** and **nine dual-source** components.
- System-on-chip is the highest modeled concentration: supplier HHI **10,000**,
  a 100% largest-supplier share, and one scenario country.
- The strategic matrix identifies one supplier in `Diversify Urgently`; the
  associated **$2.88B modeled spend at risk** is scenario exposure.

### Modeled working capital

- Latest modeled inventory is **$1.06B**.
- Fifteen warehouse-component positions are flagged for shortage risk
  (**$113.7M** inventory value), while four are flagged excess (**$62.0M**).
- System-on-chip has **$83.7M** inventory at 16.0 weighted days of supply, with
  four of six modeled warehouse positions below the critical-component band.

## 7. Top 3 procurement recommendations

1. **Validate and renegotiate the largest unfavorable modeled PPV exposure.**
   Begin with Samsung Electronics - Semiconductors in the scenario, where
   unfavorable PPV is $132.9M (4.9%). Before any supplier action, reconcile the
   scenario against actual internal contract, invoice, volume, and commodity
   data.
2. **Qualify an alternate source for the modeled sole-source system-on-chip.**
   Use technical qualification, capacity reservation, and ramp-readiness gates;
   do not infer that the modeled mapping represents Apple's real sourcing.
3. **Add targeted protection where critical inventory is thin.** Address the
   modeled system-on-chip shortage positions while separately reducing excess
   where the warehouse-level diagnostic shows working capital above band.

No savings claim is made. The PPV figures are calculable scenario exposure, not
forecast savings.

## 8. Dashboard

![Procurement Risk Overview](assets/dashboard_images/procurement_risk_overview.png)

The dashboard workbook is available at
`outputs/apple_procurement_dashboard.xlsx`. A `.pbix` file is not included; the
precise model, DAX, visual mappings, and interactions are in
[`docs/dashboard_spec.md`](docs/dashboard_spec.md).

## 9. Technical stack

- Python and `pdfplumber` for public-data extraction and fixed-seed generation
- SQLite for normalized storage, constraints, analytical views, and exports
- SQL CTEs, joins, conditional aggregation, window functions, ranking, and
  period comparisons
- Power BI-ready CSV exports plus documented DAX measures
- Excel dashboard workbook and rendered dashboard image

## 10. Repository structure

```text
.
|-- README.md
|-- data/
|   |-- raw_public/
|   |-- processed_public/
|   |-- modeled_erp/
|   |-- powerbi_exports/
|   `-- apple_procurement.sqlite
|-- docs/
|-- sql/
|-- src/data_preparation/
|-- assets/dashboard_images/
`-- outputs/
```

## 11. Limitations

- The published Apple Supplier List represents FY2023 direct-spend coverage and
  is not a live supplier ledger.
- It covers 98% of direct spend for materials, manufacturing, and assembly, not
  every Apple supplier or service provider.
- Apple does not publish supplier-level spend shares, purchase orders, pricing,
  invoices, lead times, defect rates, or inventory balances.
- All ERP transactions and component-to-supplier mappings in this project are
  modeled for demonstration.
- Public location presence does not reveal production volume, capacity,
  supplier headquarters, or spend by geography.
- Modeled component relationships must not be presented as factual Apple
  sourcing relationships without independent evidence.
- HHI bands, score weights, inventory thresholds, and matrix cutoffs are
  analytical scenario rules, not Apple policies.

## 12. How to reproduce

From the repository root, using Python with `pdfplumber` available:

```powershell
python src/data_preparation/build_project.py
```

The script extracts the supplier PDF, regenerates every CSV and
`sql/02_seed_modeled_erp.sql`, rebuilds the SQLite database, runs every SQL
view, exports Power BI tables, and fails if an error-level data-quality check
does not pass.

Run the release checks:

```powershell
python src/data_preparation/verify_project.py
```

The completed workbook and rendered dashboard image are included. The Power
BI-ready exports and dashboard specification provide the inputs needed to
recreate or extend the analytical views.
