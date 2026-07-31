# Methodology

## Analytical boundary

The project has two deliberately separate layers:

- **Public Apple:** supplier identity, Apple clean-energy symbol, and published
  manufacturing geography from the FY2023 Supplier List.
- **Modeled scenario:** component relationships, shares, contracts, orders,
  prices, delivery behavior, invoices, quality, warehouses, and inventory.

Joining a public supplier name to a modeled component does not convert the
relationship into a public fact. Every such relationship carries
`modeled_flag = 1`.

## Public supplier extraction

`build_project.py` reads pages 2-26 of the 27-page FY2023 list.

1. Horizontal table rules define each supplier row.
2. Text in the supplier column becomes `supplier_name`.
3. Country-column baselines partition location text into country groups.
4. Comma-separated state/province tokens become granular location rows.
5. The clean-energy icon's PDF bounding rectangle sets the public flag.
6. The script requires exactly 187 unique suppliers and at least one location
   for each supplier.

The single source label `China` is normalized to `China mainland` in
`dim_country`; `source_country_label` retains the published text.

## Modeled ERP generation

Random seed: `20260726`.

### Components and assignments

Eighteen representative procurement components span semiconductors, displays,
imaging, batteries, interconnect, audio, mechanical parts, materials,
packaging, and electromechanical parts.

Candidate supplier pools use company-name keywords for scenario plausibility.
The selection is not evidence of an actual Apple component relationship.
Components receive one to four suppliers. Supplier shares are drawn from noisy
positive weights and normalized to exactly 100%.

### Contracts and purchase orders

- Contract unit costs start from a component-category assumption, then receive
  independent supplier and contract noise.
- The period runs from October 2024 through September 2025.
- Six to ten POs are generated per component per month.
- Supplier selection follows modeled component shares.
- Order quantity varies around modeled annual demand.
- Expected lead time uses a category baseline; actual delivery adds independent
  supplier and random variation.
- Received quantity uses a supplier fill-rate baseline plus noise.
- Unit price combines independent supplier bias, a small period trend, and
  transaction noise.

### Invoices and intentional exceptions

Received POs generate invoices. Approximately 1.4% receive an intentionally
duplicated modeled invoice flagged with `duplicate_invoice_flag = 1`. The
quality view requires all repeated PO/amount pairs to contain a flagged record;
unflagged duplicates fail validation.

### Inventory

Monthly snapshots cover six modeled warehouses. Criticality-based target days
of supply receive component, warehouse, seasonal, and random variation.
Occasional outliers create realistic shortage/excess diagnostics.

## Supplier performance

The component scores range from 0 to 100:

| Component | Weight | Scoring approach |
|---|---:|---|
| On-time delivery | 25% | On-time rate x 100 |
| Lead-time consistency | 15% | 100 less 7 points per mean absolute lead-time deviation day |
| Price adherence | 25% | 100 less 600 points per absolute PPV ratio |
| Fill rate | 20% | Average of PO fill rate and quality-table fill rate |
| Quality | 15% | Deduction based on defect and rejection rates |

The weighted total is retained beside every underlying input and subscore.
Late-delivery performance supports the diagnosis but does not drive the final
recommendation order.

## Concentration

For supplier share \(s_i\):

`HHI = SUM(s_i^2) * 10,000`

The same calculation is applied to modeled scenario-country shares. HHI is a
relative concentration diagnostic. No threshold is attributed to Apple.

Source status:

- one supplier: `Sole source`
- two suppliers: `Dual source`
- three or more: `Multi source`

## Purchase-price variance

- PPV per unit = actual unit price - contracted unit cost
- Total PPV = received quantity x PPV per unit
- Positive PPV is unfavorable; negative PPV is favorable
- Supplier/category outputs show both absolute variance and variance percentage
- Monthly SQL uses `LAG` and a three-month rolling window

Invoices flagged as duplicates are available for control testing but do not
drive the PO-line PPV calculation.

## Inventory rules

Latest warehouse-component records are classified using scenario bands:

| Criticality | Shortage below | Excess above |
|---|---:|---:|
| Critical | 20 DOS | 55 DOS |
| High | 18 DOS | 65 DOS |
| Medium / Low | 15 DOS | 75 DOS |

These thresholds demonstrate a diagnostic workflow; they are not optimized
inventory targets and are not Apple policy.

## Strategic supplier matrix

Supplier risk:

- 60% inverse supplier-performance score
- 25% maximum modeled component share
- 15% inverse modeled scenario-country count

Strategic importance is the modeled-spend-weighted component importance,
rescaled to 0-100.

Matrix cutoffs:

- high importance: 70 or above
- high risk: 50 or above

Quadrants are `Protect`, `Diversify Urgently`, `Maintain`, and
`Replace or Renegotiate`.

## Action prioritization

`vw_action_queue` ranks all candidate exceptions. The dashboard selects
the strongest action from each requested headline theme in order:

1. cost / PPV;
2. concentration;
3. inventory / working capital.

The action queue ranks exposure, not guaranteed savings.

## Public context

Apple's FY2025 Form 10-K supports the general business framing: certain
components use single or limited sources; manufacturing relies substantially
on outsourcing partners; purchase commitments and inventory forecasting are
material continuity considerations. These company-level disclosures are never
treated as supplier-level transaction data.
