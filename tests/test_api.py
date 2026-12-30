import generator


def fake_generation(product, rules_data=None):
    return {
        "title": "示例商品标题",
        "selling_points": ["单一鸡胸肉原料", "小颗粒设计"],
        "detail_sections": [
            {"name": "首屏", "title": "训练奖励", "copy": "适合日常训练奖励与拌粮加餐。"}
        ],
        "keywords": ["宠物零食"],
    }


def test_products_api_returns_12(temp_db):
    import main
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    resp = client.get("/api/products")
    assert resp.status_code == 200
    assert len(resp.json()["products"]) == 12


def test_generate_api_and_history(temp_db, monkeypatch):
    import main
    from fastapi.testclient import TestClient

    monkeypatch.setattr(generator, "generate_content", fake_generation)
    client = TestClient(main.app)

    resp = client.post("/api/generate", json={"product_id": "PET-SNACK-001"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "passed"
    assert data["result"]["title"] == "示例商品标题"
    assert data["compliance"]["proof_missing"] is True
    assert isinstance(data["generation_id"], int)

    history = client.get("/api/generations")
    assert history.status_code == 200
    assert len(history.json()["generations"]) == 1
    assert history.json()["generations"][0]["product_id"] == "PET-SNACK-001"


def test_generate_api_returns_blocked_for_forbidden_claim(temp_db, monkeypatch):
    import main
    from fastapi.testclient import TestClient

    def bad_generation(product, rules_data=None):
        return {
            "title": "治疗猫皮肤病猫砂",
            "selling_points": ["抗菌除臭"],
            "detail_sections": [
                {"name": "首屏", "title": "抗菌", "copy": "治疗皮肤病"}
            ],
            "keywords": ["治疗"],
        }

    monkeypatch.setattr(generator, "generate_content", bad_generation)
    client = TestClient(main.app)
    resp = client.post("/api/generate", json={"product_id": "PET-LITTER-001"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "blocked"
    assert data["compliance"]["block_count"] > 0


def test_generate_api_unknown_product_returns_404(temp_db):
    import main
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    resp = client.post("/api/generate", json={"product_id": "NOT-EXIST"})
    assert resp.status_code == 404
