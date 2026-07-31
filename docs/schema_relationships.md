# Schema Relationships

```mermaid
erDiagram
    DIM_SUPPLIER {
        int supplier_id PK
        string supplier_name
        int clean_energy_program_flag
        string source_type
    }
    DIM_SUPPLIER_LOCATION {
        int supplier_location_id PK
        int supplier_id FK
        int country_id FK
        string state_province_region
        string source_country_label
        string source_type
    }
    DIM_COUNTRY {
        int country_id PK
        string country_name
        string macro_region
    }
    DIM_COMPONENT {
        string component_id PK
        string component_category
        int strategic_importance_score
        string criticality_class
        int modeled_flag
    }
    BRIDGE_SUPPLIER_COMPONENT {
        int supplier_id PK,FK
        string component_id PK,FK
        float supplier_share
        int scenario_country_id FK
        int modeled_flag
    }
    DIM_CONTRACT {
        string contract_id PK
        int supplier_id FK
        string component_id FK
        float contracted_unit_cost
        int modeled_flag
    }
    FACT_PURCHASE_ORDER {
        string po_id PK
        int supplier_id FK
        date order_date
        date expected_delivery_date
        date actual_delivery_date
        string po_status
        int modeled_flag
    }
    FACT_PO_LINE {
        string po_line_id PK
        string po_id FK
        string component_id FK
        int ordered_quantity
        int received_quantity
        float unit_price
        float contracted_unit_cost
        int modeled_flag
    }
    FACT_INVOICE {
        string invoice_id PK
        string po_id FK
        int supplier_id FK
        float invoice_amount
        int duplicate_invoice_flag
        int modeled_flag
    }
    DIM_WAREHOUSE {
        string warehouse_id PK
        string country
        string region
        int modeled_flag
    }
    FACT_INVENTORY_SNAPSHOT {
        date snapshot_date PK
        string warehouse_id PK,FK
        string component_id PK,FK
        float inventory_value
        float days_of_supply
        int modeled_flag
    }
    FACT_SUPPLIER_QUALITY {
        int supplier_id PK,FK
        string period PK
        float defect_rate
        float rejection_rate
        float fill_rate
        int modeled_flag
    }

    DIM_SUPPLIER ||--o{ DIM_SUPPLIER_LOCATION : public_location
    DIM_COUNTRY ||--o{ DIM_SUPPLIER_LOCATION : public_country
    DIM_SUPPLIER ||--o{ BRIDGE_SUPPLIER_COMPONENT : modeled_assignment
    DIM_COMPONENT ||--o{ BRIDGE_SUPPLIER_COMPONENT : modeled_assignment
    DIM_COUNTRY ||--o{ BRIDGE_SUPPLIER_COMPONENT : modeled_scenario_country
    BRIDGE_SUPPLIER_COMPONENT ||--|| DIM_CONTRACT : modeled_contract
    DIM_SUPPLIER ||--o{ FACT_PURCHASE_ORDER : modeled_po
    FACT_PURCHASE_ORDER ||--o{ FACT_PO_LINE : modeled_line
    DIM_COMPONENT ||--o{ FACT_PO_LINE : modeled_component
    FACT_PURCHASE_ORDER ||--o{ FACT_INVOICE : modeled_invoice
    DIM_SUPPLIER ||--o{ FACT_INVOICE : modeled_supplier
    DIM_WAREHOUSE ||--o{ FACT_INVENTORY_SNAPSHOT : modeled_inventory
    DIM_COMPONENT ||--o{ FACT_INVENTORY_SNAPSHOT : modeled_stock
    DIM_SUPPLIER ||--o{ FACT_SUPPLIER_QUALITY : modeled_quality
```

The relationship labels intentionally repeat `public` or `modeled`. Public
supplier geography can be analyzed without traversing
`bridge_supplier_component`. Any component-level supplier or geography result
does traverse that bridge and is therefore scenario output.
