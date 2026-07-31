# Key SQL Outputs

Outputs below are generated from `data/apple_procurement.sqlite`.

## Overview

| Metric | Result |
|---|---:|
| Public FY2023 suppliers | 187 |
| Normalized public manufacturing countries/territories | 28 |
| Public state/province location rows | 761 |
| Modeled components | 18 |
| Modeled purchase orders / lines | 1,884 / 1,884 |
| Latest modeled inventory | $1.06B |
| Gross unfavorable modeled PPV | $320.1M |
| Net unfavorable modeled PPV | $271.6M |
| Sole-source / dual-source modeled components | 1 / 9 |
| High-risk strategic suppliers | 1 |

## Top three actions

| Rank | Theme | Entity | Diagnostic |
|---:|---|---|---|
| 1 | Cost / PPV | Samsung Electronics - Semiconductors | $132.9M unfavorable modeled PPV; 4.9% |
| 2 | Concentration | System-on-chip | HHI 10,000; sole source |
| 3 | Inventory | System-on-chip | $83.7M inventory; 16.0 weighted DOS; four shortage sites |

## Public geography

| Country/territory | Suppliers with at least one published location | Share of 187 suppliers |
|---|---:|---:|
| China mainland | 157 | 84.0% |
| Taiwan | 48 | 25.7% |
| Japan | 42 | 22.5% |
| Vietnam | 35 | 18.7% |
| South Korea | 33 | 17.6% |
| United States | 26 | 13.9% |

Shares are not additive because a supplier can appear in several countries.
They are not spend or production shares.

## Data quality

All error-level checks return `PASS`: unique suppliers, foreign keys, dates,
quantities, location completeness, component-share reconciliation, unflagged
duplicate invoices, and public/modeled contamination. Twenty-eight intentionally
modeled duplicate invoice rows return `EXPECTED`.
