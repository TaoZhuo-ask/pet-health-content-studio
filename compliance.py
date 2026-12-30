import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RULES_PATH = BASE_DIR / "rules" / "compliance_rules.json"


def load_rules(path=None):
    path = Path(path) if path else RULES_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def collect_texts(generated):
    parts = []
    if generated.get("title"):
        parts.append(str(generated["title"]))
    for item in generated.get("selling_points", []) or []:
        parts.append(str(item))
    for section in generated.get("detail_sections", []) or []:
        if isinstance(section, dict):
            parts.append(str(section.get("name", "")))
            parts.append(str(section.get("title", "")))
            parts.append(str(section.get("copy", "")))
        else:
            parts.append(str(section))
    for keyword in generated.get("keywords", []) or []:
        parts.append(str(keyword))
    return parts


def check_compliance(product, generated, rules_path=None):
    rules_data = load_rules(rules_path)
    category = product.get("category")
    texts = collect_texts(generated)
    full_text = "\n".join(texts)

    merged = {}

    def add_hit(term, level, scope, rule_id, message, suggestion):
        existing = merged.get(term)
        if existing is not None:
            if existing["level"] == "block" or level == "warn":
                return
        merged[term] = {
            "term": term,
            "level": level,
            "scope": scope,
            "rule_id": rule_id,
            "message": message,
            "suggestion": suggestion,
        }

    for rule in rules_data.get("rules", []):
        if rule.get("scope") != "common" and rule.get("scope") != category:
            continue
        term = rule.get("term", "")
        if term and term in full_text:
            add_hit(
                term, rule.get("level", "warn"), rule.get("scope"),
                rule.get("id"), rule.get("message", ""), rule.get("suggestion", ""),
            )

    for term in product.get("forbidden_claims", []) or []:
        if term and term in full_text:
            add_hit(
                term, rules_data.get("product_forbidden_level", "block"),
                "product", "PRODUCT-FORBIDDEN",
                "命中商品级禁用说法", "删除或改写为输入资料中可以核实的客观表述",
            )

    hits = sorted(merged.values(), key=lambda h: (0 if h["level"] == "block" else 1, h["term"]))
    block_count = sum(1 for h in hits if h["level"] == "block")
    warn_count = sum(1 for h in hits if h["level"] == "warn")
    if block_count:
        status = "blocked"
    elif warn_count:
        status = "warning"
    else:
        status = "passed"

    disclaimers = []
    candidates = [
        product.get("disclaimer"),
        (rules_data.get("disclaimers", {}).get(category)),
        (rules_data.get("disclaimers", {}).get("sub_categories", {}).get(product.get("sub_category"))),
    ]
    for item in candidates:
        if item and item not in disclaimers:
            disclaimers.append(item)

    return {
        "status": status,
        "block_count": block_count,
        "warn_count": warn_count,
        "hits": hits,
        "proof_missing": product.get("proof_status") == "missing_demo",
        "disclaimers": disclaimers,
    }
