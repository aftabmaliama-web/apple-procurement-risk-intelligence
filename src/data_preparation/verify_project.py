"""Validate the Apple procurement portfolio project."""

from __future__ import annotations

import csv
import re
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "data/apple_procurement.sqlite"

REQUIRED_FILES = [
    "README.md",
    "data/processed_public/dim_supplier.csv",
    "data/processed_public/dim_supplier_location.csv",
    "data/processed_public/dim_country.csv",
    "data/apple_procurement.sqlite",
    "docs/source_registry.csv",
    "docs/data_dictionary.md",
    "docs/methodology.md",
    "docs/dashboard_spec.md",
    "docs/table_samples.md",
    "docs/apple_public_claims.md",
    "sql/01_schema.sql",
    "sql/02_seed_modeled_erp.sql",
    "sql/03_data_quality.sql",
    "sql/04_supplier_performance.sql",
    "sql/05_concentration_risk.sql",
    "sql/06_spend_price_variance.sql",
    "sql/07_inventory_working_capital.sql",
    "sql/08_dashboard_views.sql",
    "outputs/apple_procurement_dashboard.xlsx",
    "assets/dashboard_images/procurement_risk_overview.png",
]

EXPECTED_COUNTS = {
    "dim_supplier": 187,
    "dim_country": 28,
    "dim_supplier_location": 761,
    "dim_component": 18,
    "dim_warehouse": 6,
    "bridge_supplier_component": 46,
    "dim_contract": 46,
    "fact_purchase_order": 1884,
    "fact_po_line": 1884,
    "fact_inventory_snapshot": 1296,
    "fact_supplier_quality": 164,
}


def main() -> None:
    missing = [
        relative
        for relative in REQUIRED_FILES
        if not (ROOT / relative).is_file() or (ROOT / relative).stat().st_size == 0
    ]
    if missing:
        raise RuntimeError(f"Missing or empty required files: {missing}")

    connection = sqlite3.connect(DATABASE)
    try:
        integrity_result = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity_result != "ok":
            raise RuntimeError(
                f"SQLite integrity check failed: {integrity_result}"
            )

        foreign_key_issues = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if foreign_key_issues:
            raise RuntimeError(
                "SQLite foreign-key check returned "
                f"{len(foreign_key_issues)} issue(s)"
            )

        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in EXPECTED_COUNTS
        }
        if counts != EXPECTED_COUNTS:
            raise RuntimeError(
                f"Unexpected table counts. Expected {EXPECTED_COUNTS}, got {counts}"
            )

        failures = connection.execute(
            "SELECT check_name, issue_count FROM vw_data_quality_results "
            "WHERE check_status = 'FAIL'"
        ).fetchall()
        if failures:
            raise RuntimeError(f"Data-quality failures: {failures}")

        share_failures = connection.execute(
            "SELECT component_id, SUM(supplier_share) "
            "FROM bridge_supplier_component "
            "GROUP BY component_id "
            "HAVING ABS(SUM(supplier_share) - 1.0) > 0.0001"
        ).fetchall()
        if share_failures:
            raise RuntimeError(f"Component shares do not reconcile: {share_failures}")

        top_actions = connection.execute(
            "SELECT action_rank, action_type "
            "FROM vw_top_3_procurement_actions ORDER BY action_rank"
        ).fetchall()
        expected_actions = [
            (1, "Cost / PPV"),
            (2, "Concentration"),
            (3, "Inventory"),
        ]
        if top_actions != expected_actions:
            raise RuntimeError(
                f"Top action ordering changed: {top_actions}"
            )
    finally:
        connection.close()

    with (ROOT / "docs/source_registry.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        source_classes = {row["source_class"] for row in csv.DictReader(stream)}
    if not {"public_apple", "derived", "modeled"}.issubset(source_classes):
        raise RuntimeError(
            f"Source registry classifications incomplete: {source_classes}"
        )

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    normalized_readme = " ".join(readme.split())
    required_disclaimers = [
        "not Apple internal records",
        "FY2023",
        "modeled scenario data",
    ]
    absent = [
        phrase for phrase in required_disclaimers
        if phrase not in normalized_readme
    ]
    if absent:
        raise RuntimeError(f"README disclaimers missing: {absent}")

    broken_links: list[str] = []
    markdown_files = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    for markdown_path in markdown_files:
        markdown_text = markdown_path.read_text(encoding="utf-8")
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", markdown_text):
            clean_target = target.split("#", 1)[0].strip()
            if (
                not clean_target
                or clean_target.startswith(("http://", "https://", "mailto:"))
            ):
                continue
            if not (markdown_path.parent / clean_target).resolve().exists():
                broken_links.append(
                    f"{markdown_path.relative_to(ROOT)} -> {clean_target}"
                )
    if broken_links:
        raise RuntimeError(f"Broken local Markdown links: {broken_links}")

    export_files = list((ROOT / "data/powerbi_exports").glob("*.csv"))
    if len(export_files) < 25:
        raise RuntimeError(
            f"Expected at least 25 Power BI exports, found {len(export_files)}"
        )
    empty_exports = [path.name for path in export_files if path.stat().st_size == 0]
    if empty_exports:
        raise RuntimeError(f"Empty Power BI exports: {empty_exports}")

    print("Verification passed.")
    print(f"Required files: {len(REQUIRED_FILES)}")
    print(f"Power BI CSV exports: {len(export_files)}")
    print("Error-level data-quality checks: PASS")
    print("Top action order: cost, concentration, inventory")


if __name__ == "__main__":
    main()
