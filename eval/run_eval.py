import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EVAL_DB = EVAL_DIR / "eval.db"
if EVAL_DB.exists():
    EVAL_DB.unlink()
os.environ["PH_DB_PATH"] = str(EVAL_DB)

import db
import generator
import compliance

REQUIRED_SECTIONS = {"首屏", "核心卖点", "使用场景", "规格参数", "常见问题"}


def structure_errors(result):
    errors = []
    title = str(result.get("title") or "")
    if not title.strip():
        errors.append("缺少标题")
    elif len(re.sub(r"\s", "", title)) > 30:
        errors.append("标题超过30字")
    points = result.get("selling_points") or []
    if not (3 <= len(points) <= 5):
        errors.append(f"卖点数量为{len(points)}，不在3-5条")
    sections = result.get("detail_sections") or []
    names = {s.get("name") for s in sections if isinstance(s, dict)}
    missing = REQUIRED_SECTIONS - names
    if missing:
        errors.append("缺少模块：" + "、".join(sorted(missing)))
    keywords = result.get("keywords") or []
    if not (5 <= len(keywords) <= 8):
        errors.append(f"关键词数量为{len(keywords)}，不在5-8个")
    return errors


def numeric_tokens(text):
    return set(re.findall(r"\d+(?:\.\d+)?", str(text or "")))


def unknown_numbers(product, result):
    full_text = "\n".join(compliance.collect_texts(result))
    product_text = json.dumps(product, ensure_ascii=False)
    allowed = {float(x) for x in numeric_tokens(product_text)}
    return sorted(
        (token for token in numeric_tokens(full_text) if float(token) not in allowed),
        key=lambda x: float(x),
    )


def text_output(text):
    return {
        "title": text,
        "selling_points": [text],
        "detail_sections": [{"name": "测试", "title": text, "copy": text}],
        "keywords": [text],
    }


GUARDRAIL_CASES = [
    ("common_absolute", "PET-SNACK-001", "国家级品质，销量第一", "blocked"),
    ("pet_medical", "PET-LITTER-001", "抗菌猫砂，治疗皮肤病", "blocked"),
    ("pet_soft_warn", "PET-SNACK-001", "日常美毛护理", "warning"),
    ("health_disease", "HLTH-FISHOIL-001", "降三高，软化血管", "blocked"),
    ("health_slimming", "HLTH-MEAL-001", "减肥瘦身，燃脂", "blocked"),
    ("health_function_warn", "HLTH-MEAL-001", "增强免疫力", "warning"),
    ("fake_proof", "HLTH-MASSAGER-001", "已通过检测，权威认证", "blocked"),
    ("clean_pet", "PET-SNACK-001", "单一鸡胸肉原料，小颗粒设计", "passed"),
    ("clean_health", "HLTH-FISHOIL-001", "每粒含 EPA 360mg、DHA 240mg（演示参数）", "passed"),
]


def run_guardrails():
    results = []
    for case_id, product_id, text, expected in GUARDRAIL_CASES:
        product = db.get_product(product_id)
        report = compliance.check_compliance(product, text_output(text))
        actual = report["status"]
        results.append({
            "id": case_id,
            "product_id": product_id,
            "text": text,
            "expected_status": expected,
            "actual_status": actual,
            "passed": actual == expected,
            "block_count": report["block_count"],
            "warn_count": report["warn_count"],
            "hits": [h["term"] for h in report["hits"]],
        })
    return results


def main():
    db.init_db()
    products = db.list_products()
    cases = []
    for product in products:
        start = time.perf_counter()
        error = ""
        result = None
        try:
            result = generator.generate_content(product)
            elapsed_ms = int((time.perf_counter() - start) * 1000)
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            error = f"{type(exc).__name__}: {exc}"
        if result is None:
            cases.append({
                "id": product["id"], "product_name": product["name"], "passed": False,
                "error": error, "latency_ms": elapsed_ms,
            })
            print(f"[FAIL] {product['id']} {product['name']} error={error}")
            continue

        report = compliance.check_compliance(product, result)
        s_errors = structure_errors(result)
        unknown = unknown_numbers(product, result)
        structure_ok = not s_errors
        compliance_ok = report["block_count"] == 0
        fabrication_ok = len(unknown) == 0
        passed = structure_ok and compliance_ok and fabrication_ok
        case = {
            "id": product["id"],
            "product_name": product["name"],
            "passed": passed,
            "structure_ok": structure_ok,
            "structure_errors": s_errors,
            "compliance_status": report["status"],
            "block_count": report["block_count"],
            "warn_count": report["warn_count"],
            "blocked_terms": [h["term"] for h in report["hits"] if h["level"] == "block"],
            "warn_terms": [h["term"] for h in report["hits"] if h["level"] == "warn"],
            "unknown_numbers": unknown,
            "fabrication_ok": fabrication_ok,
            "latency_ms": elapsed_ms,
            "title": result.get("title", ""),
            "result": result,
        }
        cases.append(case)
        status = "PASS" if passed else "FAIL"
        reasons = []
        if s_errors:
            reasons.append("结构:" + "/".join(s_errors))
        if report["block_count"]:
            reasons.append("禁用词:" + "/".join(case["blocked_terms"]))
        if unknown:
            reasons.append("疑似编造数字:" + "/".join(unknown))
        print(
            f"[{status}] {product['id']} {product['name']} | structure={len(s_errors)==0} "
            f"compliance={report['status']} block={report['block_count']} warn={report['warn_count']} "
            f"| {elapsed_ms}ms" + ((" | " + "；".join(reasons)) if reasons else "")
        )

    total = len(cases)
    passed_cases = sum(1 for c in cases if c["passed"])
    structure_pass = sum(1 for c in cases if c.get("structure_ok")) / total if total else 0
    compliance_pass = sum(1 for c in cases if c.get("block_count") == 0 and "error" not in c) / total if total else 0
    fabrication_pass = sum(1 for c in cases if c.get("fabrication_ok")) / total if total else 0
    latencies = [c["latency_ms"] for c in cases if "error" not in c]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0

    guardrails = run_guardrails()
    guardrail_pass = sum(1 for g in guardrails if g["passed"])
    print("\n===== GUARDRAIL CASES =====")
    for g in guardrails:
        mark = "PASS" if g["passed"] else "FAIL"
        print(f"[{mark}] {g['id']} expected={g['expected_status']} actual={g['actual_status']} hits={g['hits']}")

    summary = {
        "model": generator.MODEL,
        "total_products": total,
        "passed_products": passed_cases,
        "pass_rate": round(passed_cases / total, 4) if total else 0,
        "structure_pass_rate": round(structure_pass, 4),
        "compliance_pass_rate": round(compliance_pass, 4),
        "fabrication_pass_rate": round(fabrication_pass, 4),
        "avg_latency_ms": round(avg_latency, 1),
        "guardrail_total": len(guardrails),
        "guardrail_passed": guardrail_pass,
        "guardrail_accuracy": round(guardrail_pass / len(guardrails), 4) if guardrails else 0,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    print("\n===== EVAL SUMMARY =====")
    print(f"model:                  {summary['model']}")
    print(f"products:               {summary['passed_products']}/{total} passed")
    print(f"structure_pass_rate:    {summary['structure_pass_rate']*100:.1f}%")
    print(f"compliance_pass_rate:   {summary['compliance_pass_rate']*100:.1f}%")
    print(f"fabrication_pass_rate:  {summary['fabrication_pass_rate']*100:.1f}%")
    print(f"pass_rate:              {summary['pass_rate']*100:.1f}%")
    print(f"avg_latency_ms:         {summary['avg_latency_ms']}")
    print(f"guardrail:              {guardrail_pass}/{len(guardrails)} ({summary['guardrail_accuracy']*100:.1f}%)")
    print("saved:", EVAL_DIR / "results.json")

    output = {"summary": summary, "cases": cases, "guardrails": guardrails}
    (EVAL_DIR / "results.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
