import compliance
from db import get_product


def clean_output():
    return {
        "title": "冻干鸡肉粒，训练奖励好搭档",
        "selling_points": ["单一鸡胸肉原料", "小颗粒设计，方便训练奖励"],
        "detail_sections": [
            {"name": "核心卖点", "title": "鸡肉原料，颗粒酥脆", "copy": "适合日常训练奖励与拌粮加餐。"}
        ],
        "keywords": ["冻干鸡肉粒", "宠物零食"],
    }


def test_clean_pet_output_passes(temp_db):
    product = temp_db.get_product("PET-SNACK-001")
    report = compliance.check_compliance(product, clean_output())
    assert report["status"] == "passed"
    assert report["block_count"] == 0
    assert report["warn_count"] == 0
    assert report["proof_missing"] is True
    assert any("演示数据" in d for d in report["disclaimers"])


def test_absolute_term_blocks(temp_db):
    product = temp_db.get_product("PET-SNACK-001")
    output = clean_output()
    output["title"] = "国家级品质冻干鸡肉粒"
    report = compliance.check_compliance(product, output)
    assert report["status"] == "blocked"
    assert any(h["term"] == "国家级" and h["level"] == "block" for h in report["hits"])


def test_health_disease_claim_blocks(temp_db):
    product = temp_db.get_product("HLTH-FISHOIL-001")
    output = clean_output()
    output["selling_points"] = ["帮助降血脂", "治疗心血管疾病"]
    report = compliance.check_compliance(product, output)
    assert report["status"] == "blocked"
    terms = {h["term"] for h in report["hits"]}
    assert "降血脂" in terms
    assert "治疗" in terms


def test_health_function_claim_warns(temp_db):
    product = temp_db.get_product("HLTH-MEAL-001")
    output = clean_output()
    output["selling_points"] = ["增强免疫力"]
    report = compliance.check_compliance(product, output)
    assert report["status"] == "warning"
    assert report["block_count"] == 0
    assert any(h["term"] == "增强免疫力" and h["level"] == "warn" for h in report["hits"])


def test_pet_medical_claim_blocks(temp_db):
    product = temp_db.get_product("PET-LITTER-001")
    output = clean_output()
    output["title"] = "抗菌除臭豆腐猫砂"
    report = compliance.check_compliance(product, output)
    assert report["status"] == "blocked"
    assert any(h["term"] == "抗菌" and h["level"] == "block" for h in report["hits"])


def test_product_level_forbidden_claim_blocks(temp_db):
    product = temp_db.get_product("PET-LITTER-001")
    output = clean_output()
    output["selling_points"] = ["预防泌尿疾病"]
    report = compliance.check_compliance(product, output)
    assert report["status"] == "blocked"
    assert any(h["term"] == "预防泌尿疾病" and h["scope"] == "product" for h in report["hits"])


def test_evidence_claim_blocked_for_demo_products(temp_db):
    product = temp_db.get_product("HLTH-MASSAGER-001")
    output = clean_output()
    output["detail_sections"][0]["copy"] = "已通过检测，权威认证"
    report = compliance.check_compliance(product, output)
    assert report["status"] == "blocked"
    terms = {h["term"] for h in report["hits"]}
    assert "检测报告" in terms or "已通过检测" in terms
