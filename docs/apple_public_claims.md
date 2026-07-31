# Apple Public Claims Used

This register lists the Apple-source claims used in project framing. Quantities
calculated by this project are marked `derived`, not quoted as Apple statements.

| Claim or result | Classification | Source | Project use |
|---|---|---|---|
| The supplier list represents 98% of direct spend for materials, manufacturing, and assembly worldwide for FY2023. | Direct Apple claim | `Apple_Supplier_List_FY2023.pdf`, page 1 | Scope and limitation |
| The list reflects suppliers as of the end of FY2023 and may include sites supporting manufacturing operations. | Direct Apple claim | Supplier List, page 27 | Freshness and location limitation |
| Suppliers marked with the symbol committed to 100% renewable energy for Apple-related production by 2030. | Direct Apple claim | Supplier List footnote | Public clean-energy flag |
| The list contains 187 unique suppliers. | Derived from Apple source | Full supplier-list enumeration | Public supplier KPI |
| The cleaned list contains 761 state/province location rows across 28 normalized countries/territories. | Derived from Apple source | Project extraction | Public geography KPI |
| Apple's global supply chain spans more than 60 countries and regions. | Direct Apple claim | `Apple_Supply_Chain_2026_Progress_Report.pdf`, "How we work with suppliers" | Network context only |
| Apple reports 895 assessments in 2025, including 216 unannounced assessments. | Direct Apple claim | 2026 Progress Report, supplier assessment section | Governance context |
| Apple evaluates supplier compliance against more than 500 criteria. | Direct Apple claim | 2026 Progress Report, assessment section | Governance context |
| Certain components are obtained from single or limited sources, and custom/new components may be available from one source. | Direct Apple disclosure | FY2025 Form 10-K, Supply of Components / Risk Factors | Concentration-risk framing |
| A significant majority of manufacturing is performed by outsourcing partners primarily in China mainland, India, Japan, South Korea, Taiwan, and Vietnam. | Direct Apple disclosure | FY2025 Form 10-K, Risk Factors | Geographic-risk framing |
| Manufacturing purchase obligations were $56.2B at September 27, 2025, with $55.4B payable within 12 months. | Direct Apple disclosure | FY2025 Form 10-K, Contractual Obligations | Working-capital context only |
| Manufacturing purchase obligations typically cover forecast component and manufacturing needs for periods up to 150 days. | Direct Apple disclosure | FY2025 Form 10-K, Risk Factors | Inventory/commitment framing |
| Identified 3TG smelters and refiners are required to participate in an annual independent third-party assessment. | Direct Apple disclosure | `Apple_Conflict_Minerals_Report_2025.pdf` / 2025 Form SD | Responsible-minerals context |
| All PO, price, supplier-share, defect, lead-time, invoice, and inventory values in this project are modeled. | Project classification | `build_project.py` and source registry | Prevents factual contamination |

Official web references:

- https://www.supplychainreports.apple/files/doc_downloads/2024/04/Apple-Supplier-List.pdf
- https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm
- https://www.sec.gov/Archives/edgar/data/320193/000114036126023149/ef20073373_sd.htm
- https://investor.apple.com/our_values/
