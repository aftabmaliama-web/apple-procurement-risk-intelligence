-- Apple Procurement Risk & Supplier Intelligence
-- SQLite schema separating Apple-published supplier facts from modeled ERP records.

PRAGMA foreign_keys = ON;

CREATE TABLE dim_supplier (
    supplier_id INTEGER PRIMARY KEY,
    supplier_name TEXT NOT NULL UNIQUE,
    clean_energy_program_flag INTEGER NOT NULL CHECK (clean_energy_program_flag IN (0, 1)),
    source_page INTEGER NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type = 'public_apple')
);

CREATE TABLE dim_country (
    country_id INTEGER PRIMARY KEY,
    country_name TEXT NOT NULL UNIQUE,
    macro_region TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type = 'derived')
);

CREATE TABLE dim_supplier_location (
    supplier_location_id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL,
    country_id INTEGER NOT NULL,
    state_province_region TEXT NOT NULL,
    source_country_label TEXT NOT NULL,
    manufacturing_region TEXT NOT NULL,
    source_page INTEGER NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type = 'public_apple'),
    FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id),
    FOREIGN KEY (country_id) REFERENCES dim_country(country_id),
    UNIQUE (supplier_id, country_id, state_province_region)
);

CREATE TABLE dim_component (
    component_id TEXT PRIMARY KEY,
    component_category TEXT NOT NULL,
    component_subcategory TEXT NOT NULL,
    strategic_importance_score INTEGER NOT NULL CHECK (strategic_importance_score BETWEEN 1 AND 5),
    criticality_class TEXT NOT NULL CHECK (criticality_class IN ('Critical', 'High', 'Medium', 'Low')),
    annual_demand_units INTEGER NOT NULL CHECK (annual_demand_units > 0),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1)
);

CREATE TABLE dim_warehouse (
    warehouse_id TEXT PRIMARY KEY,
    country TEXT NOT NULL,
    region TEXT NOT NULL,
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1)
);

CREATE TABLE bridge_supplier_component (
    supplier_id INTEGER NOT NULL,
    component_id TEXT NOT NULL,
    supplier_share REAL NOT NULL CHECK (supplier_share > 0 AND supplier_share <= 1),
    scenario_country_id INTEGER NOT NULL,
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    PRIMARY KEY (supplier_id, component_id),
    FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id),
    FOREIGN KEY (component_id) REFERENCES dim_component(component_id),
    FOREIGN KEY (scenario_country_id) REFERENCES dim_country(country_id)
);

CREATE TABLE dim_contract (
    contract_id TEXT PRIMARY KEY,
    supplier_id INTEGER NOT NULL,
    component_id TEXT NOT NULL,
    contract_start TEXT NOT NULL,
    contract_end TEXT NOT NULL,
    contracted_unit_cost REAL NOT NULL CHECK (contracted_unit_cost > 0),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    FOREIGN KEY (supplier_id, component_id)
        REFERENCES bridge_supplier_component(supplier_id, component_id)
);

CREATE TABLE fact_purchase_order (
    po_id TEXT PRIMARY KEY,
    supplier_id INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    expected_delivery_date TEXT NOT NULL,
    actual_delivery_date TEXT,
    po_status TEXT NOT NULL CHECK (po_status IN ('Received', 'Open', 'Cancelled')),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id)
);

CREATE TABLE fact_po_line (
    po_line_id TEXT PRIMARY KEY,
    po_id TEXT NOT NULL,
    component_id TEXT NOT NULL,
    ordered_quantity INTEGER NOT NULL CHECK (ordered_quantity > 0),
    received_quantity INTEGER NOT NULL CHECK (received_quantity >= 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    contracted_unit_cost REAL NOT NULL CHECK (contracted_unit_cost > 0),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    FOREIGN KEY (po_id) REFERENCES fact_purchase_order(po_id),
    FOREIGN KEY (component_id) REFERENCES dim_component(component_id)
);

CREATE TABLE fact_invoice (
    invoice_id TEXT PRIMARY KEY,
    po_id TEXT NOT NULL,
    supplier_id INTEGER NOT NULL,
    invoice_date TEXT NOT NULL,
    invoice_amount REAL NOT NULL CHECK (invoice_amount >= 0),
    payment_status TEXT NOT NULL CHECK (payment_status IN ('Paid', 'Pending', 'Disputed')),
    duplicate_invoice_flag INTEGER NOT NULL CHECK (duplicate_invoice_flag IN (0, 1)),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    FOREIGN KEY (po_id) REFERENCES fact_purchase_order(po_id),
    FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id)
);

CREATE TABLE fact_inventory_snapshot (
    snapshot_date TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    component_id TEXT NOT NULL,
    on_hand_units INTEGER NOT NULL CHECK (on_hand_units >= 0),
    inventory_value REAL NOT NULL CHECK (inventory_value >= 0),
    days_of_supply REAL NOT NULL CHECK (days_of_supply >= 0),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    PRIMARY KEY (snapshot_date, warehouse_id, component_id),
    FOREIGN KEY (warehouse_id) REFERENCES dim_warehouse(warehouse_id),
    FOREIGN KEY (component_id) REFERENCES dim_component(component_id)
);

CREATE TABLE fact_supplier_quality (
    supplier_id INTEGER NOT NULL,
    period TEXT NOT NULL,
    defect_rate REAL NOT NULL CHECK (defect_rate BETWEEN 0 AND 1),
    rejection_rate REAL NOT NULL CHECK (rejection_rate BETWEEN 0 AND 1),
    fill_rate REAL NOT NULL CHECK (fill_rate BETWEEN 0 AND 1),
    modeled_flag INTEGER NOT NULL CHECK (modeled_flag = 1),
    PRIMARY KEY (supplier_id, period),
    FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id)
);

CREATE INDEX idx_supplier_location_supplier ON dim_supplier_location(supplier_id);
CREATE INDEX idx_supplier_location_country ON dim_supplier_location(country_id);
CREATE INDEX idx_bridge_component ON bridge_supplier_component(component_id);
CREATE INDEX idx_contract_supplier_component ON dim_contract(supplier_id, component_id);
CREATE INDEX idx_po_supplier_date ON fact_purchase_order(supplier_id, order_date);
CREATE INDEX idx_po_line_po ON fact_po_line(po_id);
CREATE INDEX idx_po_line_component ON fact_po_line(component_id);
CREATE INDEX idx_invoice_po ON fact_invoice(po_id);
CREATE INDEX idx_inventory_component_date ON fact_inventory_snapshot(component_id, snapshot_date);
CREATE INDEX idx_quality_supplier_period ON fact_supplier_quality(supplier_id, period);
