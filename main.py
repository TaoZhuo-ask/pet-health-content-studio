import json
import time
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import db
import generator
from compliance import check_compliance

db.init_db()
app = FastAPI(title="猫页工坊 · 宠康 AI 版")


class GenerateRequest(BaseModel):
    product_id: str = Field(min_length=1, max_length=64)
    tone: Optional[str] = Field(default=None, max_length=20)


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/products")
def api_products():
    return {"products": db.list_products()}


@app.get("/api/products/{product_id}")
def api_product(product_id: str):
    product = db.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="演示商品不存在")
    return {"product": product}


@app.post("/api/generate")
def api_generate(req: GenerateRequest):
    product = db.get_product(req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="演示商品不存在")
    if req.tone:
        product = dict(product)
        product["tone"] = req.tone

    start = time.perf_counter()
    try:
        result = generator.generate_content(product)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"模型生成失败：{exc}")
    latency_ms = int((time.perf_counter() - start) * 1000)

    report = check_compliance(product, result)
    status = report["status"]
    request_snapshot = {"product_id": product["id"], "tone": product.get("tone")}
    generation_id = db.save_generation(
        product["id"], product["name"], request_snapshot, result, report,
        status, generator.MODEL, latency_ms,
    )
    return {
        "generation_id": generation_id,
        "status": status,
        "model": generator.MODEL,
        "latency_ms": latency_ms,
        "product": {
            "id": product["id"],
            "category": product["category"],
            "sub_category": product["sub_category"],
            "brand": product["brand"],
            "name": product["name"],
            "price": product["price"],
        },
        "result": result,
        "compliance": report,
    }


@app.get("/api/generations")
def api_generations(limit: int = 10):
    limit = max(1, min(limit, 50))
    return {"generations": db.list_generations(limit=limit)}


@app.get("/api/generations/{generation_id}")
def api_generation(generation_id: int):
    row = db.get_generation(generation_id)
    if not row:
        raise HTTPException(status_code=404, detail="生成记录不存在")
    for key in ("request_json", "response_json", "compliance_json"):
        row[key] = json.loads(row[key]) if row.get(key) else None
    return {"generation": row}
