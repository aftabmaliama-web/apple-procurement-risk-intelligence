"""Build the Apple procurement analytics dataset and SQLite database.

The script preserves Apple-published supplier names and manufacturing locations.
All component mappings and ERP-style transactions are fixed-seed modeled data.
"""

from __future__ import annotations

import csv
import math
import random
import re
import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable

import pdfplumber


ROOT = Path(__file__).resolve().parents[2]
SEED = 20260726
RNG = random.Random(SEED)

APPLE_SUPPLIER_LIST_URL = (
    "https://www.supplychainreports.apple/files/doc_downloads/2024/04/"
    "Apple-Supplier-List.pdf"
)
APPLE_2025_10K_URL = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000032019325000079/aapl-20250927.htm"
)
APPLE_2025_FORM_SD_URL = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000114036126023149/ef20073373_sd.htm"
)
APPLE_REPORTS_URL = "https://investor.apple.com/our_values/"

PUBLIC_TABLES = ["dim_supplier", "dim_country", "dim_supplier_location"]
MODELED_TABLES = [
    "dim_component",
    "dim_warehouse",
    "bridge_supplier_component",
    "dim_contract",
    "fact_purchase_order",
    "fact_po_line",
    "fact_invoice",
    "fact_inventory_snapshot",
    "fact_supplier_quality",
]

TABLE_OUTPUT_PATHS = {
    "dim_supplier": ROOT / "data/processed_public/dim_supplier.csv",
    "dim_country": ROOT / "data/processed_public/dim_country.csv",
    "dim_supplier_location": ROOT / "data/processed_public/dim_supplier_location.csv",
    **{
        table: ROOT / f"data/modeled_erp/{table}.csv"
        for table in MODELED_TABLES
    },
}

MACRO_REGION = {
    "Austria": "Europe",
    "Belgium": "Europe",
    "Brazil": "South America",
    "Cambodia": "Southeast Asia",
    "China": "East Asia",
    "China mainland": "East Asia",
    "Costa Rica": "North America",
    "Czech Republic": "Europe",
    "France": "Europe",
    "Germany": "Europe",
    "India": "South Asia",
    "Indonesia": "Southeast Asia",
    "Ireland": "Europe",
    "Israel": "West Asia",
    "Italy": "Europe",
    "Japan": "East Asia",
    "Malaysia": "Southeast Asia",
    "Malta": "Europe",
    "Mexico": "North America",
    "Morocco": "Africa",
    "Netherlands": "Europe",
    "Philippines": "Southeast Asia",
    "Portugal": "Europe",
    "Singapore": "Southeast Asia",
    "South Korea": "East Asia",
    "Switzerland": "Europe",
    "Taiwan": "East Asia",
    "Thailand": "Southeast Asia",
    "United Kingdom": "Europe",
    "United States": "North America",
    "Vietnam": "Southeast Asia",
}

COUNTRY_NORMALIZATION = {
    # One FY2023 row uses "China" while the rest use "China mainland".
    # Retain the source label on the location row and normalize the country
    # dimension so geographic analysis does not double-count the same country.
    "China": "China mainland",
}


def ensure_directories() -> None:
    for relative in [
        "data/raw_public",
        "data/processed_public",
        "data/modeled_erp",
        "data/powerbi_exports",
        "docs",
        "sql",
        "src/data_preparation",
        "assets/dashboard_images",
        "outputs",
        "tmp/pdfs",
        "tmp/spreadsheets",
    ]:
        (ROOT / relative).mkdir(parents=True, exist_ok=True)

def normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def group_words_into_lines(words: list[dict[str, Any]], tolerance: float = 2.0) -> list[dict[str, Any]]:
    groups: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: (item["top"], item["x0"])):
        if not groups:
            groups.append([word])
            continue
        current_top = sum(item["top"] for item in groups[-1]) / len(groups[-1])
        if abs(word["top"] - current_top) <= tolerance:
            groups[-1].append(word)
        else:
            groups.append([word])

    lines: list[dict[str, Any]] = []
    for group in groups:
        ordered = sorted(group, key=lambda item: item["x0"])
        lines.append(
            {
                "text": normalized_text(" ".join(item["text"] for item in ordered)),
                "center": sum((item["top"] + item["bottom"]) / 2 for item in ordered)
                / len(ordered),
            }
        )
    return lines


def extract_public_supplier_data() -> dict[str, list[dict[str, Any]]]:
    """Extract FY2023 suppliers and locations from the visually structured PDF."""

    pdf_path = ROOT / "data/raw_public/Apple_Supplier_List_FY2023.pdf"
    suppliers: list[dict[str, Any]] = []
    raw_location_groups: list[dict[str, Any]] = []

    with pdfplumber.open(pdf_path) as document:
        for page_number, page in enumerate(document.pages[1:26], start=2):
            row_boundaries = sorted(
                {
                    round(line["top"], 2)
                    for line in page.lines
                    if abs(line["top"] - line["bottom"]) < 0.5
                    and abs(line["x0"] - 156.0) < 2.0
                    and abs(line["x1"] - 540.0) < 2.0
                    and 100 < line["top"] < 760
                }
            )
            if len(row_boundaries) < 2:
                raise RuntimeError(f"No supplier rows detected on PDF page {page_number}")

            words = page.extract_words(x_tolerance=1.5, y_tolerance=2.5)
            flag_rectangles = [
                rectangle
                for rectangle in page.rects
                if 35.0 <= rectangle["x0"] <= 37.0
                and 50.0 <= rectangle["x1"] <= 60.0
                and 100 < rectangle["top"] < 730
            ]

            for row_start, row_end in zip(row_boundaries, row_boundaries[1:]):
                name_crop = page.crop((158, row_start + 1, 538, row_end - 1))
                name_text = normalized_text(
                    (name_crop.extract_text(x_tolerance=1.5, y_tolerance=3) or "")
                    .replace("\n", " ")
                )
                if not name_text:
                    raise RuntimeError(
                        f"Blank supplier name on page {page_number}, row {row_start}"
                    )

                supplier_id = len(suppliers) + 1
                clean_energy_flag = int(
                    any(
                        row_start <= rectangle["top"] < row_end
                        for rectangle in flag_rectangles
                    )
                )
                suppliers.append(
                    {
                        "supplier_id": supplier_id,
                        "supplier_name": name_text,
                        "clean_energy_program_flag": clean_energy_flag,
                        "source_page": page_number,
                        "source_type": "public_apple",
                    }
                )

                country_words = [
                    word
                    for word in words
                    if word["x0"] >= 940
                    and word["top"] >= row_start
                    and word["bottom"] <= row_end + 1
                ]
                region_words = [
                    word
                    for word in words
                    if 540 <= word["x0"] < 940
                    and word["top"] >= row_start
                    and word["bottom"] <= row_end + 1
                ]
                country_lines = group_words_into_lines(country_words)
                region_lines = group_words_into_lines(region_words)
                if not country_lines:
                    raise RuntimeError(
                        f"No country detected for {name_text} on page {page_number}"
                    )

                for index, country_line in enumerate(country_lines):
                    lower = (
                        row_start
                        if index == 0
                        else (country_lines[index - 1]["center"] + country_line["center"]) / 2
                    )
                    upper = (
                        row_end
                        if index == len(country_lines) - 1
                        else (
                            country_line["center"] + country_lines[index + 1]["center"]
                        )
                        / 2
                    )
                    matching_regions = [
                        line["text"]
                        for line in region_lines
                        if lower <= line["center"] < upper
                    ]
                    region_text = normalized_text(" ".join(matching_regions))
                    raw_location_groups.append(
                        {
                            "supplier_id": supplier_id,
                            "country_name": country_line["text"],
                            "region_text": region_text or country_line["text"],
                            "source_page": page_number,
                        }
                    )

    if len(suppliers) != 187:
        raise RuntimeError(
            f"Expected 187 FY2023 suppliers, extracted {len(suppliers)}"
        )
    if len({row["supplier_name"].casefold() for row in suppliers}) != len(suppliers):
        raise RuntimeError("Duplicate normalized supplier names detected after extraction")

    country_names = sorted(
        {
            COUNTRY_NORMALIZATION.get(row["country_name"], row["country_name"])
            for row in raw_location_groups
        }
    )
    unmapped = sorted(set(country_names) - set(MACRO_REGION))
    if unmapped:
        raise RuntimeError(f"Macro-region mapping missing countries: {unmapped}")

    countries = [
        {
            "country_id": index,
            "country_name": country_name,
            "macro_region": MACRO_REGION[country_name],
            "source_type": "derived",
        }
        for index, country_name in enumerate(country_names, start=1)
    ]
    country_id_by_name = {
        row["country_name"]: row["country_id"] for row in countries
    }

    locations: list[dict[str, Any]] = []
    seen_locations: set[tuple[int, int, str]] = set()
    for group in raw_location_groups:
        individual_regions = [
            normalized_text(region)
            for region in re.split(r"\s*,\s*", group["region_text"])
            if normalized_text(region)
        ]
        for individual_region in individual_regions:
            normalized_country_name = COUNTRY_NORMALIZATION.get(
                group["country_name"], group["country_name"]
            )
            country_id = country_id_by_name[normalized_country_name]
            key = (group["supplier_id"], country_id, individual_region)
            if key in seen_locations:
                continue
            seen_locations.add(key)
            locations.append(
                {
                    "supplier_location_id": len(locations) + 1,
                    "supplier_id": group["supplier_id"],
                    "country_id": country_id,
                    "state_province_region": individual_region,
                    "source_country_label": group["country_name"],
                    "manufacturing_region": MACRO_REGION[normalized_country_name],
                    "source_page": group["source_page"],
                    "source_type": "public_apple",
                }
            )

    suppliers_with_locations = {row["supplier_id"] for row in locations}
    if len(suppliers_with_locations) != len(suppliers):
        missing = sorted(
            row["supplier_name"]
            for row in suppliers
            if row["supplier_id"] not in suppliers_with_locations
        )
        raise RuntimeError(f"Suppliers without extracted locations: {missing}")

    return {
        "dim_supplier": suppliers,
        "dim_country": countries,
        "dim_supplier_location": locations,
    }


COMPONENT_SPECS = [
    ("CMP001", "Semiconductors", "System-on-chip", 5, "Critical", 24_000_000, 115.00, "foundry", 1),
    ("CMP002", "Semiconductors", "NAND flash", 5, "Critical", 30_000_000, 28.00, "memory", 2),
    ("CMP003", "Semiconductors", "DRAM", 5, "Critical", 30_000_000, 32.00, "memory", 2),
    ("CMP004", "Semiconductors", "Power management IC", 4, "High", 48_000_000, 9.00, "analog", 3),
    ("CMP005", "Semiconductors", "RF front-end", 5, "Critical", 36_000_000, 35.00, "rf", 2),
    ("CMP006", "Displays", "OLED display", 5, "Critical", 21_000_000, 65.00, "display", 2),
    ("CMP007", "Displays", "Touch sensor assembly", 4, "High", 22_000_000, 18.00, "display", 3),
    ("CMP008", "Imaging", "Camera module", 5, "Critical", 35_000_000, 45.00, "imaging", 2),
    ("CMP009", "Imaging", "Optical lens", 4, "High", 40_000_000, 12.00, "imaging", 3),
    ("CMP010", "Energy Storage", "Battery cell", 5, "Critical", 24_000_000, 18.00, "battery", 2),
    ("CMP011", "Interconnect", "PCB and flexible circuit", 4, "High", 42_000_000, 9.00, "pcb", 3),
    ("CMP012", "Interconnect", "Connectors", 3, "Medium", 90_000_000, 2.50, "connector", 4),
    ("CMP013", "Audio", "Acoustic module", 4, "High", 34_000_000, 14.00, "acoustic", 2),
    ("CMP014", "Mechanical", "Precision enclosure", 4, "High", 23_000_000, 30.00, "mechanical", 3),
    ("CMP015", "Materials", "Adhesives and protective films", 2, "Low", 90_000_000, 1.20, "adhesives", 4),
    ("CMP016", "Materials", "Cover glass", 4, "High", 25_000_000, 21.00, "glass", 2),
    ("CMP017", "Packaging", "Printed packaging", 1, "Low", 28_000_000, 3.50, "packaging", 4),
    ("CMP018", "Electromechanical", "Haptics and micro-motors", 4, "High", 26_000_000, 8.50, "electromechanical", 2),
]

POOL_KEYWORDS = {
    "foundry": [
        "taiwan semiconductor manufacturing",
        "samsung electronics",
        "intel corporation",
    ],
    "memory": [
        "micron",
        "kioxia",
        "sk hynix",
        "samsung electronics",
        "winbond",
        "western digital",
    ],
    "analog": [
        "analog devices",
        "texas instruments",
        "infineon",
        "nxp",
        "stmicro",
        "diodes",
    ],
    "rf": [
        "broadcom",
        "qualcomm",
        "nxp",
        "stmicro",
        "infineon",
        "cirrus logic",
        "murata",
    ],
    "display": [
        "display",
        "boe technology",
        "sharp",
        "tpk holding",
        "general interface",
        "samsung display",
        "lg display",
    ],
    "imaging": [
        "innotek",
        "largan",
        "cowell",
        "genius electronic optical",
        "sony",
        "crystal-optech",
        "ofilm",
        "sunny optical",
    ],
    "battery": [
        "battery",
        "energy solution",
        "sunwoda",
        "samsung sdi",
        "desay",
        "cosmx",
        "varta",
        "byd",
    ],
    "pcb": [
        "printed circuit",
        "unimicron",
        "compeq",
        "zhen ding",
        "flexium",
        "tripod",
        "career technology",
        "at & s",
        "nan ya pcb",
        "unitech",
    ],
    "connector": [
        "amphenol",
        "hirose",
        "molex",
        "aviation electronics",
        "foxlink",
        "interplex",
        "cheng uei",
    ],
    "acoustic": [
        "aac acoustic",
        "goertek",
        "knowles",
        "cirrus",
        "foster electric",
    ],
    "mechanical": [
        "foxconn",
        "hon hai",
        "luxshare",
        "jabil",
        "catcher",
        "biel",
        "lens technology",
        "lingyi",
        "byd",
        "pegatron",
        "wistron",
        "compal",
        "flex limited",
    ],
    "adhesives": [
        "3m",
        "henkel",
        "dexerials",
        "keiwa",
        "nitto",
    ],
    "glass": [
        "corning",
        "agc",
        "biel crystal",
        "lens technology",
    ],
    "packaging": [
        "printing",
        "cymmetrik",
        "cosmosupply",
        "golden arrow",
        "hama naka",
    ],
    "electromechanical": [
        "minebeamitsumi",
        "nidec",
        "tdk",
        "murata",
        "alps alpine",
    ],
}

LEAD_DAYS_BY_CATEGORY = {
    "Semiconductors": 55,
    "Displays": 42,
    "Imaging": 38,
    "Energy Storage": 35,
    "Interconnect": 29,
    "Audio": 32,
    "Mechanical": 36,
    "Materials": 24,
    "Packaging": 20,
    "Electromechanical": 34,
}


def weighted_choice(items: list[Any], weights: list[float]) -> Any:
    threshold = RNG.random() * sum(weights)
    cumulative = 0.0
    for item, weight in zip(items, weights):
        cumulative += weight
        if threshold <= cumulative:
            return item
    return items[-1]


def make_shares(count: int) -> list[float]:
    if count == 1:
        return [1.0]
    if count == 2:
        primary = RNG.uniform(0.58, 0.74)
        shares = [primary, 1.0 - primary]
        RNG.shuffle(shares)
        return [round(value, 6) for value in shares]
    raw = [RNG.gammavariate(2.2, 1.0) + 0.4 for _ in range(count)]
    total = sum(raw)
    shares = [round(value / total, 6) for value in raw]
    shares[-1] = round(1.0 - sum(shares[:-1]), 6)
    return shares


def months_between(start_year: int, start_month: int, count: int) -> list[date]:
    months: list[date] = []
    year, month = start_year, start_month
    for _ in range(count):
        months.append(date(year, month, 1))
        month += 1
        if month == 13:
            month = 1
            year += 1
    return months


def month_end(month_start: date) -> date:
    if month_start.month == 12:
        next_month = date(month_start.year + 1, 1, 1)
    else:
        next_month = date(month_start.year, month_start.month + 1, 1)
    return next_month - timedelta(days=1)


def generate_modeled_data(
    public_data: dict[str, list[dict[str, Any]]]
) -> dict[str, list[dict[str, Any]]]:
    suppliers = public_data["dim_supplier"]
    countries = public_data["dim_country"]
    locations = public_data["dim_supplier_location"]
    supplier_by_id = {row["supplier_id"]: row for row in suppliers}
    country_by_id = {row["country_id"]: row for row in countries}
    supplier_countries: dict[int, list[int]] = defaultdict(list)
    for location in locations:
        if location["country_id"] not in supplier_countries[location["supplier_id"]]:
            supplier_countries[location["supplier_id"]].append(location["country_id"])

    components = [
        {
            "component_id": spec[0],
            "component_category": spec[1],
            "component_subcategory": spec[2],
            "strategic_importance_score": spec[3],
            "criticality_class": spec[4],
            "annual_demand_units": spec[5],
            "modeled_flag": 1,
        }
        for spec in COMPONENT_SPECS
    ]
    component_meta = {
        spec[0]: {
            "category": spec[1],
            "subcategory": spec[2],
            "importance": spec[3],
            "criticality": spec[4],
            "annual_demand": spec[5],
            "base_cost": spec[6],
            "pool": spec[7],
            "supplier_count": spec[8],
        }
        for spec in COMPONENT_SPECS
    }

    warehouses = [
        {"warehouse_id": "WH001", "country": "United States", "region": "Americas", "modeled_flag": 1},
        {"warehouse_id": "WH002", "country": "Netherlands", "region": "Europe", "modeled_flag": 1},
        {"warehouse_id": "WH003", "country": "Singapore", "region": "Southeast Asia", "modeled_flag": 1},
        {"warehouse_id": "WH004", "country": "China mainland", "region": "East Asia", "modeled_flag": 1},
        {"warehouse_id": "WH005", "country": "India", "region": "South Asia", "modeled_flag": 1},
        {"warehouse_id": "WH006", "country": "Japan", "region": "East Asia", "modeled_flag": 1},
    ]
    warehouse_shares = {
        "WH001": 0.24,
        "WH002": 0.14,
        "WH003": 0.19,
        "WH004": 0.19,
        "WH005": 0.12,
        "WH006": 0.12,
    }

    supplier_cost_factor = {
        supplier["supplier_id"]: RNG.uniform(0.94, 1.06) for supplier in suppliers
    }
    supplier_ppv_bias = {
        supplier["supplier_id"]: RNG.uniform(-0.025, 0.045) for supplier in suppliers
    }
    supplier_delay_bias = {
        supplier["supplier_id"]: RNG.uniform(-3.8, 0.8) for supplier in suppliers
    }
    supplier_fill_base = {
        supplier["supplier_id"]: RNG.uniform(0.945, 0.997) for supplier in suppliers
    }
    supplier_defect_base = {
        supplier["supplier_id"]: RNG.uniform(0.0025, 0.024) for supplier in suppliers
    }

    pool_supplier_ids: dict[str, list[int]] = {}
    for pool_name, keywords in POOL_KEYWORDS.items():
        candidates = [
            supplier["supplier_id"]
            for supplier in suppliers
            if any(
                keyword in supplier["supplier_name"].casefold()
                for keyword in keywords
            )
        ]
        RNG.shuffle(candidates)
        pool_supplier_ids[pool_name] = candidates

    bridge: list[dict[str, Any]] = []
    contracts: list[dict[str, Any]] = []
    contract_lookup: dict[tuple[int, str], dict[str, Any]] = {}
    assignment_lookup: dict[str, list[dict[str, Any]]] = {}
    used_fallbacks: list[str] = []

    for component in components:
        meta = component_meta[component["component_id"]]
        candidates = list(pool_supplier_ids[meta["pool"]])
        RNG.shuffle(candidates)
        if len(candidates) < meta["supplier_count"]:
            used_fallbacks.append(component["component_id"])
            remaining = [
                supplier["supplier_id"]
                for supplier in suppliers
                if supplier["supplier_id"] not in candidates
            ]
            RNG.shuffle(remaining)
            candidates.extend(remaining)
        selected = candidates[: meta["supplier_count"]]
        shares = make_shares(len(selected))
        assignment_rows: list[dict[str, Any]] = []
        for supplier_id, share in zip(selected, shares):
            scenario_country_id = RNG.choice(supplier_countries[supplier_id])
            bridge_row = {
                "supplier_id": supplier_id,
                "component_id": component["component_id"],
                "supplier_share": share,
                "scenario_country_id": scenario_country_id,
                "modeled_flag": 1,
            }
            bridge.append(bridge_row)
            assignment_rows.append(bridge_row)

            cost = (
                meta["base_cost"]
                * supplier_cost_factor[supplier_id]
                * RNG.uniform(0.97, 1.03)
            )
            contract_row = {
                "contract_id": f"CTR{len(contracts) + 1:04d}",
                "supplier_id": supplier_id,
                "component_id": component["component_id"],
                "contract_start": "2024-09-01",
                "contract_end": "2025-12-31",
                "contracted_unit_cost": round(cost, 4),
                "modeled_flag": 1,
            }
            contracts.append(contract_row)
            contract_lookup[(supplier_id, component["component_id"])] = contract_row
        assignment_lookup[component["component_id"]] = assignment_rows

    if used_fallbacks:
        raise RuntimeError(
            "Curated supplier keyword pools were insufficient for: "
            + ", ".join(used_fallbacks)
        )

    purchase_orders: list[dict[str, Any]] = []
    po_lines: list[dict[str, Any]] = []
    invoices: list[dict[str, Any]] = []
    months = months_between(2024, 10, 12)
    macro_price_trend = {
        month.isoformat()[:7]: -0.008 + index * 0.0022
        for index, month in enumerate(months)
    }

    po_counter = 0
    invoice_counter = 0
    for component in components:
        component_id = component["component_id"]
        meta = component_meta[component_id]
        assignments = assignment_lookup[component_id]
        assignment_ids = [row["supplier_id"] for row in assignments]
        assignment_weights = [row["supplier_share"] for row in assignments]
        for month in months:
            orders_this_month = 6 + meta["importance"] // 2 + RNG.randint(0, 2)
            for _ in range(orders_this_month):
                po_counter += 1
                supplier_id = weighted_choice(assignment_ids, assignment_weights)
                contract = contract_lookup[(supplier_id, component_id)]
                order_day = RNG.randint(1, min(20, month_end(month).day))
                order_date = date(month.year, month.month, order_day)
                expected_lead = (
                    LEAD_DAYS_BY_CATEGORY[meta["category"]] + RNG.randint(-4, 4)
                )
                expected_delivery = order_date + timedelta(days=expected_lead)

                status_roll = RNG.random()
                if month == months[-1] and status_roll < 0.045:
                    status = "Open"
                elif status_roll < 0.015:
                    status = "Cancelled"
                else:
                    status = "Received"

                actual_delivery: date | None = None
                if status == "Received":
                    delivery_delta = round(
                        RNG.gauss(supplier_delay_bias[supplier_id], 3.2)
                    )
                    actual_delivery = expected_delivery + timedelta(
                        days=delivery_delta
                    )
                    if actual_delivery < order_date:
                        actual_delivery = order_date

                monthly_demand = meta["annual_demand"] / 12.0
                ordered_quantity = max(
                    100,
                    int(
                        round(
                            monthly_demand
                            / orders_this_month
                            * RNG.uniform(0.72, 1.32)
                            / 100
                        )
                        * 100
                    ),
                )
                if status == "Received":
                    realized_fill = max(
                        0.82,
                        min(
                            1.0,
                            supplier_fill_base[supplier_id]
                            + RNG.gauss(0, 0.012),
                        ),
                    )
                    received_quantity = min(
                        ordered_quantity,
                        int(round(ordered_quantity * realized_fill)),
                    )
                else:
                    received_quantity = 0

                month_key = month.isoformat()[:7]
                price_multiplier = (
                    1.0
                    + supplier_ppv_bias[supplier_id]
                    + macro_price_trend[month_key]
                    + RNG.gauss(0, 0.014)
                )
                price_multiplier = max(0.86, min(1.16, price_multiplier))
                unit_price = round(
                    contract["contracted_unit_cost"] * price_multiplier, 4
                )
                po_id = f"PO{po_counter:06d}"
                purchase_orders.append(
                    {
                        "po_id": po_id,
                        "supplier_id": supplier_id,
                        "order_date": order_date.isoformat(),
                        "expected_delivery_date": expected_delivery.isoformat(),
                        "actual_delivery_date": (
                            actual_delivery.isoformat()
                            if actual_delivery is not None
                            else None
                        ),
                        "po_status": status,
                        "modeled_flag": 1,
                    }
                )
                po_lines.append(
                    {
                        "po_line_id": f"POL{po_counter:06d}",
                        "po_id": po_id,
                        "component_id": component_id,
                        "ordered_quantity": ordered_quantity,
                        "received_quantity": received_quantity,
                        "unit_price": unit_price,
                        "contracted_unit_cost": contract["contracted_unit_cost"],
                        "modeled_flag": 1,
                    }
                )

                if status == "Received" and actual_delivery is not None:
                    invoice_counter += 1
                    invoice_date = actual_delivery + timedelta(
                        days=RNG.randint(1, 10)
                    )
                    amount = round(received_quantity * unit_price, 2)
                    payment_roll = RNG.random()
                    payment_status = (
                        "Paid"
                        if payment_roll < 0.84
                        else "Pending"
                        if payment_roll < 0.97
                        else "Disputed"
                    )
                    invoices.append(
                        {
                            "invoice_id": f"INV{invoice_counter:06d}",
                            "po_id": po_id,
                            "supplier_id": supplier_id,
                            "invoice_date": invoice_date.isoformat(),
                            "invoice_amount": amount,
                            "payment_status": payment_status,
                            "duplicate_invoice_flag": 0,
                            "modeled_flag": 1,
                        }
                    )
                    if RNG.random() < 0.014:
                        invoice_counter += 1
                        invoices.append(
                            {
                                "invoice_id": f"INV{invoice_counter:06d}",
                                "po_id": po_id,
                                "supplier_id": supplier_id,
                                "invoice_date": (
                                    invoice_date + timedelta(days=1)
                                ).isoformat(),
                                "invoice_amount": amount,
                                "payment_status": "Pending",
                                "duplicate_invoice_flag": 1,
                                "modeled_flag": 1,
                            }
                        )

    modeled_supplier_ids = sorted({row["supplier_id"] for row in bridge})
    quality_rows: list[dict[str, Any]] = []
    for supplier_id in modeled_supplier_ids:
        for period in ["2024-Q4", "2025-Q1", "2025-Q2", "2025-Q3"]:
            defect_rate = max(
                0.001,
                min(
                    0.05,
                    supplier_defect_base[supplier_id] + RNG.gauss(0, 0.0025),
                ),
            )
            rejection_rate = max(
                0.0005,
                min(0.04, defect_rate * RNG.uniform(0.45, 0.8)),
            )
            reported_fill = max(
                0.88,
                min(
                    1.0,
                    supplier_fill_base[supplier_id] + RNG.gauss(0, 0.008),
                ),
            )
            quality_rows.append(
                {
                    "supplier_id": supplier_id,
                    "period": period,
                    "defect_rate": round(defect_rate, 5),
                    "rejection_rate": round(rejection_rate, 5),
                    "fill_rate": round(reported_fill, 5),
                    "modeled_flag": 1,
                }
            )

    inventory_rows: list[dict[str, Any]] = []
    target_dos = {"Critical": 35, "High": 45, "Medium": 55, "Low": 65}
    component_dos_bias = {
        component["component_id"]: RNG.uniform(-14, 18)
        for component in components
    }
    warehouse_dos_bias = {
        warehouse["warehouse_id"]: RNG.uniform(-7, 8)
        for warehouse in warehouses
    }
    weighted_contract_cost = {}
    for component in components:
        assignment_rows = assignment_lookup[component["component_id"]]
        weighted_contract_cost[component["component_id"]] = sum(
            row["supplier_share"]
            * contract_lookup[
                (row["supplier_id"], component["component_id"])
            ]["contracted_unit_cost"]
            for row in assignment_rows
        )

    for month_index, month in enumerate(months):
        snapshot_date = month_end(month)
        for component in components:
            component_id = component["component_id"]
            meta = component_meta[component_id]
            for warehouse in warehouses:
                warehouse_id = warehouse["warehouse_id"]
                dos = (
                    target_dos[meta["criticality"]]
                    + component_dos_bias[component_id]
                    + warehouse_dos_bias[warehouse_id]
                    + math.sin(month_index / 2.2) * 5
                    + RNG.gauss(0, 7)
                )
                outlier_roll = RNG.random()
                if outlier_roll < 0.035:
                    dos *= RNG.uniform(0.25, 0.48)
                elif outlier_roll > 0.965:
                    dos *= RNG.uniform(1.55, 2.05)
                dos = max(4.0, min(125.0, dos))
                daily_allocated_demand = (
                    meta["annual_demand"] / 365.0 * warehouse_shares[warehouse_id]
                )
                on_hand_units = int(round(daily_allocated_demand * dos))
                inventory_value = (
                    on_hand_units * weighted_contract_cost[component_id]
                )
                inventory_rows.append(
                    {
                        "snapshot_date": snapshot_date.isoformat(),
                        "warehouse_id": warehouse_id,
                        "component_id": component_id,
                        "on_hand_units": on_hand_units,
                        "inventory_value": round(inventory_value, 2),
                        "days_of_supply": round(dos, 2),
                        "modeled_flag": 1,
                    }
                )

    return {
        "dim_component": components,
        "dim_warehouse": warehouses,
        "bridge_supplier_component": bridge,
        "dim_contract": contracts,
        "fact_purchase_order": purchase_orders,
        "fact_po_line": po_lines,
        "fact_invoice": invoices,
        "fact_inventory_snapshot": inventory_rows,
        "fact_supplier_quality": quality_rows,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise RuntimeError(f"Refusing to write empty CSV: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def write_seed_sql(all_data: dict[str, list[dict[str, Any]]]) -> None:
    table_order = PUBLIC_TABLES + MODELED_TABLES
    destination = ROOT / "sql/02_seed_modeled_erp.sql"
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(
            "-- Reproducible seed generated by src/data_preparation/build_project.py\n"
            "-- Public supplier/location rows are extracted from Apple's FY2023 list.\n"
            "-- All component mappings and ERP records are modeled scenario data.\n\n"
            "PRAGMA foreign_keys = ON;\nBEGIN TRANSACTION;\n"
        )
        for table_name in table_order:
            rows = all_data[table_name]
            columns = list(rows[0].keys())
            stream.write(
                f"\n-- {table_name}: {len(rows):,} rows\n"
                f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES\n"
            )
            values = [
                "(" + ", ".join(sql_literal(row[column]) for column in columns) + ")"
                for row in rows
            ]
            stream.write(",\n".join(values))
            stream.write(";\n")
        stream.write("\nCOMMIT;\n")


def build_source_registry(all_data: dict[str, list[dict[str, Any]]]) -> None:
    public_field_classes = {
        "dim_supplier": {
            "supplier_id": "derived",
            "supplier_name": "public_apple",
            "clean_energy_program_flag": "public_apple",
            "source_page": "derived",
            "source_type": "derived",
        },
        "dim_country": {
            "country_id": "derived",
            "country_name": "public_apple",
            "macro_region": "derived",
            "source_type": "derived",
        },
        "dim_supplier_location": {
            "supplier_location_id": "derived",
            "supplier_id": "derived",
            "country_id": "derived",
            "state_province_region": "public_apple",
            "source_country_label": "public_apple",
            "manufacturing_region": "derived",
            "source_page": "derived",
            "source_type": "derived",
        },
    }
    descriptions = {
        "supplier_name": "Supplier name as published by Apple.",
        "clean_energy_program_flag": "Apple clean-energy program designation from the FY2023 list icon.",
        "country_name": "Manufacturing country/territory label as published by Apple.",
        "state_province_region": "Published manufacturing state, province, or region token.",
        "source_country_label": "Country label exactly as published by Apple before analytical normalization.",
        "macro_region": "Analyst-assigned grouping of published country labels.",
        "manufacturing_region": "Analyst-assigned macro region for the published location.",
        "source_page": "PDF page from which the row was extracted.",
        "source_type": "Metadata classification used to separate public and modeled data.",
        "modeled_flag": "Always 1 for scenario/model records; not Apple internal data.",
    }
    registry_rows: list[dict[str, Any]] = []
    for table_name in PUBLIC_TABLES + MODELED_TABLES:
        for field_name in all_data[table_name][0].keys():
            if table_name in public_field_classes:
                source_class = public_field_classes[table_name][field_name]
                source_reference = APPLE_SUPPLIER_LIST_URL
            else:
                source_class = "modeled"
                source_reference = (
                    "src/data_preparation/build_project.py; fixed seed "
                    f"{SEED}"
                )
            registry_rows.append(
                {
                    "table_name": table_name,
                    "field_name": field_name,
                    "source_class": source_class,
                    "source_reference": source_reference,
                    "description": descriptions.get(
                        field_name,
                        (
                            "Modeled procurement scenario field."
                            if source_class == "modeled"
                            else "Derived key or metadata field."
                        ),
                    ),
                }
            )
    write_csv(ROOT / "docs/source_registry.csv", registry_rows)


def build_database() -> Path:
    database_path = ROOT / "data/apple_procurement.sqlite"
    if database_path.exists():
        database_path.unlink()
    connection = sqlite3.connect(database_path)
    try:
        for filename in [
            "01_schema.sql",
            "02_seed_modeled_erp.sql",
            "03_data_quality.sql",
            "04_supplier_performance.sql",
            "05_concentration_risk.sql",
            "06_spend_price_variance.sql",
            "07_inventory_working_capital.sql",
            "08_dashboard_views.sql",
        ]:
            script = (ROOT / "sql" / filename).read_text(encoding="utf-8")
            connection.executescript(script)
        connection.commit()
    finally:
        connection.close()
    return database_path


POWERBI_EXPORTS = PUBLIC_TABLES + MODELED_TABLES + [
    "vw_data_quality_results",
    "vw_supplier_performance",
    "vw_component_concentration",
    "vw_category_concentration",
    "vw_supplier_criticality",
    "vw_public_geographic_exposure",
    "vw_modeled_component_geography",
    "vw_ppv_detail",
    "vw_ppv_by_supplier_category",
    "vw_ppv_monthly",
    "vw_inventory_detail",
    "vw_inventory_working_capital",
    "vw_inventory_monthly",
    "vw_strategic_supplier_matrix",
    "vw_dashboard_overview",
    "vw_action_queue",
    "vw_top_3_procurement_actions",
]

EXPORT_ORDER_BY = {
    "vw_data_quality_results": "check_name",
    "vw_supplier_performance": "supplier_performance_score DESC",
    "vw_component_concentration": "strategic_importance_score DESC, supplier_hhi DESC",
    "vw_category_concentration": "supplier_hhi DESC",
    "vw_supplier_criticality": "critical_component_count DESC, modeled_component_count DESC",
    "vw_public_geographic_exposure": "public_supplier_count DESC, country_name",
    "vw_modeled_component_geography": "component_id, scenario_component_share DESC",
    "vw_ppv_by_supplier_category": "total_price_variance DESC",
    "vw_ppv_monthly": "order_month",
    "vw_inventory_working_capital": "inventory_value DESC",
    "vw_inventory_monthly": "snapshot_date",
    "vw_strategic_supplier_matrix": "supplier_risk_score DESC",
    "vw_action_queue": "action_rank",
    "vw_top_3_procurement_actions": "action_rank",
}


def export_database_objects(database_path: Path) -> None:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    try:
        for object_name in POWERBI_EXPORTS:
            order_clause = (
                f" ORDER BY {EXPORT_ORDER_BY[object_name]}"
                if object_name in EXPORT_ORDER_BY
                else ""
            )
            rows = [
                dict(row)
                for row in connection.execute(
                    f"SELECT * FROM {object_name}{order_clause}"
                )
            ]
            write_csv(
                ROOT / "data/powerbi_exports" / f"{object_name}.csv",
                rows,
            )
    finally:
        connection.close()


def markdown_table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    def clean(value: Any) -> str:
        if value is None:
            return ""
        return str(value).replace("|", "\\|").replace("\n", " ")

    output = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    output.extend(
        "| " + " | ".join(clean(value) for value in row) + " |"
        for row in rows
    )
    return "\n".join(output)


def write_table_samples(database_path: Path) -> None:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    sections = [
        "# Sample Rows from Every Base Table",
        "",
        "Public Apple facts and modeled scenario tables are shown separately.",
        "",
    ]
    try:
        for table_name in PUBLIC_TABLES + MODELED_TABLES:
            cursor = connection.execute(f"SELECT * FROM {table_name} LIMIT 3")
            rows = cursor.fetchall()
            headers = [description[0] for description in cursor.description]
            layer = "public Apple" if table_name in PUBLIC_TABLES else "modeled"
            sections.extend(
                [
                    f"## `{table_name}` ({layer})",
                    "",
                    markdown_table(headers, ([row[header] for header in headers] for row in rows)),
                    "",
                ]
            )
    finally:
        connection.close()
    (ROOT / "docs/table_samples.md").write_text(
        "\n".join(sections), encoding="utf-8"
    )


def write_pipeline_manifest(all_data: dict[str, list[dict[str, Any]]]) -> None:
    row_counts = [
        {"table_name": table_name, "row_count": len(rows)}
        for table_name, rows in all_data.items()
    ]
    write_csv(ROOT / "docs/table_row_counts.csv", row_counts)

    assumptions = [
        ("Random seed", str(SEED), "Reproducibility", "Modeled"),
        ("Scenario period", "2024-10 through 2025-09", "Twelve monthly periods", "Modeled"),
        ("Components", str(len(COMPONENT_SPECS)), "Representative procurement categories; not disclosed Apple BOMs", "Modeled"),
        ("Supplier-component mappings", "Curated name-keyword pools, then fixed-seed selection", "Plausible scenario only; not factual Apple sourcing relationships", "Modeled"),
        ("Supplier shares", "One to four suppliers per component; normalized to 100%", "Creates sole/dual/multi-source variation", "Modeled"),
        ("Contract costs", "Category base cost x independent supplier and contract noise", "No Apple unit-price data used", "Modeled"),
        ("PO volume", "6-10 orders per component per month", "Quantity scales to modeled annual demand", "Modeled"),
        ("Delivery dates", "Category lead-time baseline plus supplier and random variation", "Received, open, and cancelled statuses", "Modeled"),
        ("Invoices", "One per received PO plus ~1.4% intentionally flagged duplicates", "Supports data-quality demonstration", "Modeled"),
        ("Inventory", "Six modeled warehouses; criticality-based target DOS plus noise/outliers", "Diagnostic, not optimization", "Modeled"),
        ("External country risk", "Not used", "Avoids unnecessary third-party risk scoring", "Method"),
    ]
    write_csv(
        ROOT / "docs/model_assumptions.csv",
        [
            {
                "assumption": row[0],
                "value_or_rule": row[1],
                "rationale": row[2],
                "classification": row[3],
            }
            for row in assumptions
        ],
    )


def write_repository_tree() -> None:
    excluded_parts = {".git", "tmp", "node_modules", "__pycache__"}
    excluded_root_files = {
        "Apple_Conflict_Minerals_Report_2025.pdf",
        "Apple_Supplier_Code_and_Responsibility_Standards_2025.pdf",
        "Apple_Supplier_List_FY2023.pdf",
        "Apple_Supply_Chain_2026_Progress_Report.pdf",
        "SOURCE_NOTES.txt",
    }
    files = sorted(
        path.relative_to(ROOT)
        for path in ROOT.rglob("*")
        if path.is_file()
        and not any(part in excluded_parts for part in path.relative_to(ROOT).parts)
        and not (path.parent == ROOT and path.name in excluded_root_files)
        and not (path.parent == ROOT and path.name.startswith("PROJECT_"))
        and path.name != "supplier_list_extracted.txt"
        and not path.name.endswith(".inspect.ndjson")
    )
    lines = ["# Repository file tree"]
    for relative in files:
        depth = len(relative.parts) - 1
        lines.append(f"{'  ' * depth}- {relative.as_posix()}")
    (ROOT / "docs/repository_tree.txt").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    ensure_directories()
    public_data = extract_public_supplier_data()
    modeled_data = generate_modeled_data(public_data)
    all_data = {**public_data, **modeled_data}
    for table_name, destination in TABLE_OUTPUT_PATHS.items():
        write_csv(destination, all_data[table_name])
    write_seed_sql(all_data)
    build_source_registry(all_data)
    write_pipeline_manifest(all_data)
    database_path = build_database()
    export_database_objects(database_path)
    write_table_samples(database_path)
    write_repository_tree()

    connection = sqlite3.connect(database_path)
    try:
        dq = connection.execute(
            "SELECT check_name, issue_count, check_status "
            "FROM vw_data_quality_results ORDER BY check_name"
        ).fetchall()
        failed = [row for row in dq if row[2] == "FAIL"]
        if failed:
            raise RuntimeError(f"Data quality checks failed: {failed}")
        overview = connection.execute(
            "SELECT * FROM vw_dashboard_overview"
        ).fetchone()
    finally:
        connection.close()

    print(
        "Build complete:",
        f"{len(public_data['dim_supplier'])} public suppliers,",
        f"{len(public_data['dim_supplier_location'])} public location rows,",
        f"{len(modeled_data['fact_purchase_order'])} modeled POs.",
    )
    print("Dashboard overview:", overview)


if __name__ == "__main__":
    main()
