import json

import generator


def test_build_messages_contains_product_facts_and_rules(temp_db):
    product = temp_db.get_product("PET-LITTER-001")
    messages = generator.build_messages(product)
    system_prompt = messages[0]["content"]
    user_prompt = messages[1]["content"]
    assert "不得编造" in system_prompt
    assert "抗菌" in system_prompt
    assert "预防泌尿疾病" in system_prompt
    assert "该演示商品没有真实检测报告" in system_prompt
    assert "原味豆腐猫砂" in user_prompt
    assert "豆腐渣与玉米淀粉为主要原料" in user_prompt
    assert "未提供" in user_prompt


def test_parse_generated_accepts_code_fence():
    payload = {
        "title": "示例标题",
        "selling_points": ["卖点一", "卖点二"],
        "detail_sections": [
            {"name": "首屏", "title": "首屏标题", "copy": "首屏文案"}
        ],
        "keywords": ["关键词一", "关键词二"],
    }
    text = "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"
    result = generator.parse_generated(text)
    assert result["title"] == "示例标题"
    assert result["selling_points"] == ["卖点一", "卖点二"]
    assert result["detail_sections"][0]["name"] == "首屏"
    assert result["keywords"] == ["关键词一", "关键词二"]


def test_parse_generated_rejects_incomplete_output():
    try:
        generator.parse_generated('{"title": "只有标题"}')
    except ValueError:
        return
    raise AssertionError("缺少必要字段时应抛出 ValueError")


class FakeResponse:
    def __init__(self, content):
        self.choices = [type("Choice", (), {"message": type("Msg", (), {"content": content})()})()]


class FakeCompletions:
    def __init__(self, content):
        self.content = content
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return FakeResponse(self.content)


class FakeClient:
    def __init__(self, content):
        self.chat = type("Chat", (), {"completions": FakeCompletions(content)})()


def test_generate_content_uses_model_and_parses(temp_db, monkeypatch):
    product = temp_db.get_product("PET-SNACK-001")
    payload = {
        "title": "冻结鸡肉粒 训练奖励",
        "selling_points": ["单一鸡胸肉原料", "小颗粒设计"],
        "detail_sections": [
            {"name": "首屏", "title": "训练奖励", "copy": "适合日常训练奖励"}
        ],
        "keywords": ["冻干鸡肉粒"],
    }
    fake_client = FakeClient(json.dumps(payload, ensure_ascii=False))
    monkeypatch.setattr(generator, "get_client", lambda: fake_client)
    result = generator.generate_content(product)
    assert result["title"] == payload["title"]
    assert fake_client.chat.completions.kwargs["model"] == generator.MODEL
    assert fake_client.chat.completions.kwargs["messages"][0]["role"] == "system"
