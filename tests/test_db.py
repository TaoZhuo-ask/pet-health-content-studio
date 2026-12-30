import collections


def test_init_db_seeds_12_demo_products(temp_db):
    products = temp_db.list_products()
    assert len(products) == 12
    counts = collections.Counter(p["sub_category"] for p in products)
    assert counts == {
        "宠物零食": 2,
        "猫砂": 2,
        "营养膏": 2,
        "鱼油": 2,
        "按摩仪": 2,
        "代餐": 2,
    }


def test_get_product_parses_json_fields(temp_db):
    product = temp_db.get_product("PET-SNACK-001")
    assert product["name"] == "猫犬通用冻干鸡肉粒 100g"
    assert product["category"] == "pet"
    assert isinstance(product["points"], list) and len(product["points"]) == 3
    assert product["proof"] == []
    assert product["proof_status"] == "missing_demo"
    assert product["is_demo"] is True


def test_get_missing_product_returns_none(temp_db):
    assert temp_db.get_product("NOT-EXIST") is None


def test_save_and_list_generation(temp_db):
    generation_id = temp_db.save_generation(
        "PET-SNACK-001",
        "猫犬通用冻干鸡肉粒 100g",
        {"product_id": "PET-SNACK-001", "tone": "warm"},
        {"title": "示例标题", "selling_points": ["卖点一"], "detail_sections": [], "keywords": []},
        {"status": "passed", "block_count": 0, "warn_count": 0, "hits": []},
        "passed",
        "test-model",
        123,
    )
    assert isinstance(generation_id, int)
    rows = temp_db.list_generations(limit=10)
    assert len(rows) == 1
    assert rows[0]["product_id"] == "PET-SNACK-001"
    assert rows[0]["status"] == "passed"
    saved = temp_db.get_generation(generation_id)
    assert saved["model"] == "test-model"
    assert "示例标题" in saved["response_json"]
