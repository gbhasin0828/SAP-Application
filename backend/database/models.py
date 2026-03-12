"""
database/models.py
Table creation and seed data for Azure SQL Server — SAP database.
Tables: vendor_master, purchase_orders, po_line_items, posted_documents, audit_log

Changes from SQLite version:
- TEXT -> NVARCHAR(...)
- REAL -> FLOAT
- INTEGER PRIMARY KEY AUTOINCREMENT -> INT IDENTITY(1,1) PRIMARY KEY
- CREATE TABLE IF NOT EXISTS -> existence check via sys.objects
- PRAGMA removed
- conn.execute() -> cursor.execute()
"""

from datetime import datetime
from database.connection import get_connection


# ── Helpers ────────────────────────────────────────────────────────────────────

def _table_exists(cursor, table_name: str) -> bool:
    cursor.execute(
        "SELECT COUNT(*) FROM sys.objects WHERE object_id = OBJECT_ID(?) AND type = 'U'",
        table_name,
    )
    return cursor.fetchone()[0] > 0


# ── DDL ────────────────────────────────────────────────────────────────────────

_DDL = {
    "vendor_master": """
        CREATE TABLE vendor_master (
            id              NVARCHAR(50)  PRIMARY KEY,
            name            NVARCHAR(255) NOT NULL,
            tax_id          NVARCHAR(100),
            payment_terms   NVARCHAR(50),
            currency        NVARCHAR(10)  NOT NULL,
            bank_account    NVARCHAR(100),
            contact_email   NVARCHAR(255),
            contact_phone   NVARCHAR(50),
            address         NVARCHAR(500),
            status          NVARCHAR(50)  NOT NULL,
            created_at      NVARCHAR(50)  NOT NULL,
            updated_at      NVARCHAR(50)  NOT NULL
        )
    """,
    "purchase_orders": """
        CREATE TABLE purchase_orders (
            id              NVARCHAR(50)  PRIMARY KEY,
            vendor_id       NVARCHAR(50)  NOT NULL,
            currency        NVARCHAR(10)  NOT NULL,
            total_amount    FLOAT         NOT NULL,
            status          NVARCHAR(50)  NOT NULL,
            payment_terms   NVARCHAR(50),
            delivery_date   NVARCHAR(50),
            cost_center     NVARCHAR(50),
            notes           NVARCHAR(1000),
            created_at      NVARCHAR(50)  NOT NULL,
            updated_at      NVARCHAR(50)  NOT NULL,
            FOREIGN KEY (vendor_id) REFERENCES vendor_master(id)
        )
    """,
    "po_line_items": """
        CREATE TABLE po_line_items (
            id              INT IDENTITY(1,1) PRIMARY KEY,
            po_id           NVARCHAR(50)  NOT NULL,
            line_number     INT           NOT NULL,
            description     NVARCHAR(500) NOT NULL,
            quantity        FLOAT         NOT NULL,
            unit_price      FLOAT         NOT NULL,
            total_price     FLOAT         NOT NULL,
            unit_of_measure NVARCHAR(20),
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id)
        )
    """,
    "posted_documents": """
        CREATE TABLE posted_documents (
            doc_number      NVARCHAR(50)  PRIMARY KEY,
            vendor_id       NVARCHAR(50)  NOT NULL,
            po_id           NVARCHAR(50),
            invoice_number  NVARCHAR(100) NOT NULL,
            invoice_date    NVARCHAR(50),
            currency        NVARCHAR(10)  NOT NULL,
            total_amount    FLOAT         NOT NULL,
            tax_amount      FLOAT,
            pdf_source      NVARCHAR(500),
            posted_by       NVARCHAR(100),
            posted_at       NVARCHAR(50)  NOT NULL,
            FOREIGN KEY (vendor_id) REFERENCES vendor_master(id),
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id)
        )
    """,
    "audit_log": """
        CREATE TABLE audit_log (
            id              INT IDENTITY(1,1) PRIMARY KEY,
            action          NVARCHAR(100) NOT NULL,
            record_id       NVARCHAR(100) NOT NULL,
            table_name      NVARCHAR(100),
            changed_fields  NVARCHAR(MAX),
            old_values      NVARCHAR(MAX),
            new_values      NVARCHAR(MAX),
            performed_by    NVARCHAR(100),
            performed_at    NVARCHAR(50)  NOT NULL
        )
    """,
}


# ── Seed ───────────────────────────────────────────────────────────────────────

def _seed(conn):
    now = datetime.utcnow().isoformat()
    cursor = conn.cursor()

    cursor.executemany(
        """INSERT INTO vendor_master
           (id, name, tax_id, payment_terms, currency, bank_account,
            contact_email, contact_phone, address, status, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        [
            ("VEND-001", "Pfizer Chemicals Ltd",   "TAX-PF-001", "Net30", "USD",
             "BANK-001", "ap@pfizer-chem.com",    "+1-212-555-0101",
             "235 E 42nd St, New York, NY 10017",      "Active", now, now),
            ("VEND-002", "BioSupply Europe GmbH",  "TAX-BS-002", "Net60", "EUR",
             "BANK-002", "invoices@biosupply.eu", "+49-89-555-0202",
             "Leopoldstr 12, 80802 Munich, Germany",   "Active", now, now),
            ("VEND-003", "MedPack India Pvt Ltd",  "TAX-MP-003", "Net45", "USD",
             "BANK-003", "accounts@medpack.in",   "+91-22-555-0303",
             "BKC Complex, Mumbai 400051, India",       "Active", now, now),
            ("VEND-004", "LabEquip Solutions Inc", "TAX-LE-004", "Net30", "USD",
             "BANK-004", "billing@labequip.com",  "+1-617-555-0404",
             "100 Cambridge St, Boston, MA 02114",      "Inactive", now, now),
            ("VEND-005", "CryoTech Supplies Corp", "TAX-CT-005", "Net60", "USD",
             "BANK-005", "ar@cryotech.com",       "+1-312-555-0505",
             "500 W Madison St, Chicago, IL 60661",     "Active", now, now),
        ]
    )

    cursor.executemany(
        """INSERT INTO purchase_orders
           (id, vendor_id, currency, total_amount, status, payment_terms,
            delivery_date, cost_center, notes, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        [
            ("PO-2026-0001", "VEND-001", "USD", 45000.00, "Open",
             "Net30", "2026-04-15", "CC-1001",
             "API-grade raw materials for Q2 production batch.", now, now),
            ("PO-2026-0002", "VEND-002", "EUR", 28500.00, "Open",
             "Net60", "2026-03-30", "CC-1002",
             "Chromatography columns and buffer solutions.",     now, now),
            ("PO-2026-0003", "VEND-003", "USD", 12750.00, "Open",
             "Net45", "2026-05-01", "CC-1003",
             "Primary and secondary packaging materials.",        now, now),
            ("PO-2026-0004", "VEND-005", "USD", 67200.00, "Open",
             "Net60", "2026-06-01", "CC-1004",
             "Liquid nitrogen storage dewars and accessories.",   now, now),
            ("PO-2026-0005", "VEND-001", "USD", 18900.00, "Closed",
             "Net30", "2026-02-28", "CC-1001",
             "Excipients — fully invoiced and paid.",             now, now),
        ]
    )

    cursor.executemany(
        """INSERT INTO po_line_items
           (po_id, line_number, description, quantity, unit_price, total_price, unit_of_measure)
           VALUES (?,?,?,?,?,?,?)""",
        [
            ("PO-2026-0001", 1, "Acetonitrile HPLC Grade",       500,  45.00, 22500.00, "L"),
            ("PO-2026-0001", 2, "Sodium Chloride USP",          1000,  12.50, 12500.00, "KG"),
            ("PO-2026-0001", 3, "Hydrochloric Acid 37%",         200,  50.00, 10000.00, "L"),
            ("PO-2026-0002", 1, "Protein A Chromatography Col",   10, 1500.00, 15000.00, "EA"),
            ("PO-2026-0002", 2, "Phosphate Buffer Solution",     500,  27.00, 13500.00, "L"),
            ("PO-2026-0003", 1, "HDPE Bottles 500ml",           5000,   1.50,  7500.00, "EA"),
            ("PO-2026-0003", 2, "Tamper-Evident Caps",          5000,   0.45,  2250.00, "EA"),
            ("PO-2026-0003", 3, "GMP Labels — Batch 2026-Q2",  10000,   0.30,  3000.00, "EA"),
            ("PO-2026-0004", 1, "LN2 Dewar 50L",                  20, 1800.00, 36000.00, "EA"),
            ("PO-2026-0004", 2, "LN2 Dewar 100L",                 10, 2800.00, 28000.00, "EA"),
            ("PO-2026-0004", 3, "Transfer Hose Assembly",          20,  160.00,  3200.00, "EA"),
            ("PO-2026-0005", 1, "Microcrystalline Cellulose",    300,   38.00, 11400.00, "KG"),
            ("PO-2026-0005", 2, "Magnesium Stearate",            150,   50.00,  7500.00, "KG"),
        ]
    )

    conn.commit()
    print("[DB] Seeded: 5 vendors, 5 POs, 13 PO line items.")


# ── Init ───────────────────────────────────────────────────────────────────────

def init_db():
    """Create all tables. Seed only if vendor_master is empty."""
    conn = get_connection()
    cursor = conn.cursor()

    for table_name, ddl in _DDL.items():
        if not _table_exists(cursor, table_name):
            cursor.execute(ddl)
            conn.commit()
            print(f"[DB] Created table: {table_name}")

    if cursor.execute("SELECT COUNT(*) FROM vendor_master").fetchone()[0] == 0:
        _seed(conn)
    else:
        print("[DB] Database ready.")

    conn.close()


# Initialise on import
init_db()