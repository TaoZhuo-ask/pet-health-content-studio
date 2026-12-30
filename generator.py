import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from compliance import load_rules

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
_client = None

TONE_TEXT = {
    "warm": "温和专业、语气亲切",
    "sharp": "直接有力、重点突出",
    "lifestyle": "生活方式感、场景化",
    "editorial": "克制高级、简洁",
    "playful": "轻松有趣",
}


def get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.getenv("LLM_BASE_URL"),
            api_key=os.getenv("LLM_API_KEY"),
        )
    return _client


def terms_for_prompt(product, rules_data):
    category = product.get("category")
    terms = []
    for rule in rules_data.get("rules", []):
        if rule.get("scope") in ("common", category):
            term = rule.get("term")
            if term and term not in terms:
                terms.append(term)
    for term in product.get("forbidden_claims", []) or []:
        if term and term not in terms:
            terms.append(term)
    return terms


def build_messages(product, rules_data=None):
    rules_data = rules_data or load_rules()
    category = product.get("category")
    terms = terms_for_prompt(product, rules_data)
    tone_desc = TONE_TEXT.get(product.get("tone"), "温和专业、语气亲切")
    category_rule = (
        "该商品属于大健康类目，只是普通食品/用品演示商品，不是药品或医疗器械。"
        "不得做疾病预防、治疗、保健功效、减重瘦身等暗示。"
        if category == "health"
        else
        "该商品属于宠物类目，是宠物食品/用品演示商品，不能替代兽药或主粮。"
        "不得写治疗、消炎、抗菌、抗病毒、驱虫等医疗或保健功效。"
    )
    system_prompt = f"""你是一名合规优先的电商商品内容策划，服务于宠物用品和大健康消费品类目。
请根据给定的演示商品资料，生成可直接用于商品详情页的中文文案。

【硬性要求】
1. 只能使用商品资料里已有的品牌、名称、价格、卖点、规格、权益、目标人群；不得编造成分、含量、参数、检测报告、认证、销量、排名、用户评价。
2. {category_rule}
3. 该演示商品没有真实检测报告、认证或销量数据，不得写“已通过检测”“权威认证”“检测报告”“销量第一”“好评”等未提供的内容。
4. 禁止出现以下词语（含明显变体和否定句）：{"、".join(terms)}
5. 文案要客观、具体、可读，不做夸张承诺；没有提供的信息宁可不写。
6. 只输出一个合法 JSON 对象，不要 Markdown 代码块，不要额外解释。
7. 不要在正文中撰写免责声明，也不要写“不能替代药物治疗”“不能治疗”这类含禁用词的说明；免责声明会由系统在页面下方单独展示，文案中一律不要出现禁用词表里的词（即使是否定表达）。

【JSON 结构】
{{
  "title": "商品标题，不超过30个字",
  "selling_points": ["3到5条卖点，每条一句"],
  "detail_sections": [
    {{"name": "首屏", "title": "首屏标题", "copy": "首屏正文"}},
    {{"name": "核心卖点", "title": "核心卖点标题", "copy": "核心卖点正文"}},
    {{"name": "使用场景", "title": "使用场景标题", "copy": "使用场景正文"}},
    {{"name": "规格参数", "title": "规格参数标题", "copy": "规格参数正文"}},
    {{"name": "常见问题", "title": "常见问题标题", "copy": "常见问题正文"}}
  ],
  "keywords": ["5到8个搜索关键词"]
}}
语气要求：{tone_desc}。"""
    user_prompt = f"""商品资料（全部为演示数据）：
商品ID：{product.get('id')}
类目：{product.get('category_label')} / {product.get('sub_category')}
品牌：{product.get('brand')}
名称：{product.get('name')}
到手价：¥{product.get('price')}
目标人群：{product.get('target_audience')}
调性：{product.get('tone')}
核心卖点（只能使用这些卖点及其事实）：
{chr(10).join('- ' + p for p in product.get('points', []))}
规格参数：
{chr(10).join('- ' + s for s in product.get('specs', []))}
权益：
{chr(10).join('- ' + o for o in product.get('offers', []))}
真实检测报告/认证/销量：未提供

请严格按系统要求的 JSON 结构输出。"""
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def parse_generated(text):
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("模型没有返回 JSON 对象")
    data = json.loads(raw[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("模型返回的 JSON 不是对象")

    title = str(data.get("title") or "").strip()
    selling_points = [
        str(x).strip() for x in (data.get("selling_points") or []) if str(x).strip()
    ][:5]
    detail_sections = []
    for section in data.get("detail_sections") or []:
        if not isinstance(section, dict):
            continue
        name = str(section.get("name") or "").strip()
        sec_title = str(section.get("title") or "").strip()
        copy = str(section.get("copy") or "").strip()
        if name and sec_title and copy:
            detail_sections.append({"name": name, "title": sec_title, "copy": copy})
    keywords = [
        str(x).strip() for x in (data.get("keywords") or []) if str(x).strip()
    ][:10]
    if not title or not selling_points or not detail_sections:
        raise ValueError("模型输出缺少 title / selling_points / detail_sections")
    return {
        "title": title,
        "selling_points": selling_points,
        "detail_sections": detail_sections,
        "keywords": keywords,
    }


def generate_content(product, rules_data=None):
    rules_data = rules_data or load_rules()
    messages = build_messages(product, rules_data)
    response = get_client().chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.4,
    )
    return parse_generated(response.choices[0].message.content)
