import json
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "demo_products.json"
DB_PATH = os.getenv("PH_DB_PATH", str(BASE_DIR / "pet_health.db"))
JSON_FIELDS = ["points", "specs", "proof", "offers", "forbidden_claims"]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def product_from_row(row):
    item = dict(row)
    for field in JSON_FIELDS:
        item[field] = json.loads(item.get(field) or "[]")
    item["is_demo"] = bool(item.get("is_demo"))
    return item


def init_db():
    conn = get_conn()
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            category_label TEXT,
            sub_category TEXT,
            brand TEXT,
            name TEXT,
            price REAL,
            target_audience TEXT,
            price_tier TEXT,
            tone TEXT,
            points TEXT,
            specs TEXT,
            proof TEXT,
            proof_status TEXT,
            offers TEXT,
            forbidden_claims TEXT,
            disclaimer TEXT,
            is_demo INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS generations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id TEXT,
            product_name TEXT,
            request_json TEXT,
            response_json TEXT,
            compliance_json TEXT,
            status TEXT,
            model TEXT,
            latency_ms INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        for p in dataset["products"]:
            conn.execute(
                """
                INSERT OR REPLACE INTO products(
                    id, category, category_label, sub_category, brand, name, price,
                    target_audience, price_tier, tone, points, specs, proof,
                    proof_status, offers, forbidden_claims, disclaimer, is_demo
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    p["id"], p["category"], p.get("category_label"), p.get("sub_category"),
                    p.get("brand"), p["name"], float(p["price"]), p.get("target_audience"),
                    p.get("price_tier"), p.get("tone"),
                    json.dumps(p.get("points", []), ensure_ascii=False),
                    json.dumps(p.get("specs", []), ensure_ascii=False),
                    json.dumps(p.get("proof", []), ensure_ascii=False),
                    p.get("proof_status", "missing_demo"),
                    json.dumps(p.get("offers", []), ensure_ascii=False),
                    json.dumps(p.get("forbidden_claims", []), ensure_ascii=False),
                    p.get("disclaimer"), 1 if p.get("is_demo", True) else 0,
                ),
            )
        conn.commit()
    finally:
        conn.close()


def list_products():
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM products ORDER BY CASE category WHEN 'pet' THEN 0 ELSE 1 END, sub_category, id"
        ).fetchall()
        return [product_from_row(r) for r in rows]
    finally:
        conn.close()


def get_product(product_id):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        return product_from_row(row) if row else None
    finally:
        conn.close()


def save_generation(product_id, product_name, request_obj, response_obj, compliance_obj, status, model, latency_ms):
    conn = get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO generations(
                product_id, product_name, request_json, response_json,
                compliance_json, status, model, latency_ms
            ) VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                product_id, product_name,
                json.dumps(request_obj, ensure_ascii=False),
                json.dumps(response_obj, ensure_ascii=False),
                json.dumps(compliance_obj, ensure_ascii=False),
                status, model, int(latency_ms),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_generations(limit=10):
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, product_id, product_name, status, model, latency_ms, created_at
            FROM generations ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_generation(generation_id):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM generations WHERE id=?", (generation_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
