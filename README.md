# 猫页工坊 · 宠康 AI 版

合规导向的电商商品内容生成工作台，聚焦 **宠物用品** 与 **大健康消费品** 两个类目：从演示商品库选择商品，调用 DeepSeek 生成标题、卖点、详情页模块和搜索关键词，再经过分层规则做合规检查，并保存生成历史。

> 全部品牌、商品、价格、规格、权益与检测信息均为**合成演示数据**；规则表仅用于学习演示，不构成法律意见、医疗建议或正式广告审查意见。

## 功能

- **12 个演示商品**：宠物零食 / 猫砂 / 营养膏、鱼油 / 按摩仪 / 代餐，每子类 2 个，全部写入 SQLite。
- **AI 结构化生成**：DeepSeek 输出 JSON，包含商品标题、3～5 条卖点、5 个详情页模块（首屏、核心卖点、使用场景、规格参数、常见问题）和 5～8 个关键词。
- **合规检查引擎**：126 条规则，分通用（36）、大健康（60）、宠物（30）三层，另有每个商品的禁用说法。
  - `block`（必须修改）：绝对化用语、疾病治疗/预防、瘦身燃脂、宠物医疗宣称、虚构检测认证等。
  - `warn`（需人工复核）：部分保健/美容/功效类表述。
- **演示数据保护**：12 个商品的 `proof` 均为空（`proof_status: missing_demo`），系统禁止生成“已通过检测 / 权威认证 / 检测报告 / 销量第一”等无依据表述。
- **生成历史**：每次输入、输出、合规结果和耗时存入 SQLite，可在页面“最近生成”中回看。
- **前端工作台**：延续旧版“猫页工坊”的视觉风格，支持选择商品、选择调性、生成、查看合规提示与免责声明、复制全文、打印/PDF。
- **可测试与可评测**：19 个单元测试 + 12 条真实生成评测 + 9 条合规拦截回归用例。

## 架构

```
浏览器 static/index.html
   │  GET /api/products          → 加载 12 个演示商品
   │  POST /api/generate         → {product_id, tone}
   ▼
FastAPI (main.py)
   │  db.get_product(product_id)
   ▼
generator.py
   │  1. build_messages：商品事实 + 类目要求 + 禁用词表 + JSON 结构
   │  2. 调 DeepSeek（deepseek-chat）
   │  3. parse_generated：校验并解析 JSON
   ▼
compliance.py
   │  按通用 + 类目 + 商品级规则检查输出文本
   │  → blocked / warning / passed，附命中词与建议
   ▼
db.save_generation()
   │  写入 generations 历史
   ▼
返回 {status, result, compliance, product, latency_ms, model}

data/demo_products.json ──(init_db)──► SQLite: products / generations
rules/compliance_rules.json ─────────► compliance.py
```

## 技术栈

| 层 | 选型 | 说明 |
|---|---|---|
| 后端 | FastAPI + Uvicorn | REST API，自动生成 `/docs` |
| 对话模型 | DeepSeek `deepseek-chat` | OpenAI 兼容接口，JSON 结构化输出 |
| 存储 | SQLite | 商品库 + 生成历史，零配置 |
| 规则 | JSON 规则表 + Python 检查引擎 | 规则可版本管理、便于单元测试 |
| 前端 | 原生 HTML/CSS/JS | 不使用构建工具，沿用旧版视觉风格 |
| 测试 | pytest + httpx | 19 个测试，使用临时数据库与假模型 |
| 评测 | eval/run_eval.py | 真实调用 DeepSeek，输出结构化评测结果 |

> 对比上一个项目（智能客服）不需要 embedding / RAG：这里的知识是**固定商品资料 + 规则表**，重点是“只用给定事实生成 + 合规检查”。

## 快速开始

### 1. 环境要求

- Python 3.10+
- DeepSeek API Key（在 `https://platform.deepseek.com` 创建）

### 2. 安装依赖

```powershell
git clone https://github.com/TaoZhuo-ask/pet-health-content-studio.git
cd pet-health-content-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. 配置 `.env`

```powershell
Copy-Item .env.example .env
```

编辑 `.env`：

```ini
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-你的key
LLM_MODEL=deepseek-chat
```

### 4. 启动

```powershell
python -m uvicorn main:app --reload --port 8000
```

打开浏览器访问 `http://127.0.0.1:8000/`；接口文档在 `http://127.0.0.1:8000/docs`。

首次启动会自动建表，并从 `data/demo_products.json` 导入 12 个演示商品。

### 5. 使用

1. 左侧选择演示商品（如 `猫犬通用冻干鸡肉粒 100g` 或 `深海鱼油软胶囊 60粒`）；
2. 选择文案调性（温和专业 / 直接有力 / 生活方式感 / 克制高级 / 轻松有梗）；
3. 点击 **AI 生成详情页文案**；
4. 右侧查看标题、卖点、5 个详情页模块、关键词、合规提示和免责声明；
5. 在左侧“最近生成”里点击历史记录，可回看之前的生成结果。

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端页面 |
| GET | `/health` | 健康检查 |
| GET | `/api/products` | 12 个演示商品列表 |
| GET | `/api/products/{product_id}` | 单个演示商品详情 |
| POST | `/api/generate` | 按商品生成文案并做合规检查 |
| GET | `/api/generations?limit=8` | 最近生成记录（元数据） |
| GET | `/api/generations/{id}` | 某次生成的完整输入/输出/合规结果 |

`POST /api/generate` 示例：

```json
{"product_id": "PET-SNACK-001", "tone": "warm"}
```

返回：

```json
{
  "generation_id": 1,
  "status": "passed",
  "model": "deepseek-chat",
  "latency_ms": 2500,
  "result": {
    "title": "喵鲜冻干鸡肉粒100g 猫犬通用训练奖励拌粮",
    "selling_points": ["单一鸡胸肉原料，配方简洁", "..."],
    "detail_sections": [
      {"name": "首屏", "title": "...", "copy": "..."}
    ],
    "keywords": ["冻干鸡肉粒", "..."]
  },
  "compliance": {
    "status": "passed",
    "block_count": 0,
    "warn_count": 0,
    "hits": [],
    "proof_missing": true,
    "disclaimers": ["演示数据，非真实商品。..."]
  }
}
```

## 项目结构

```
pet-health-studio/
├─ main.py                 # FastAPI 入口与接口
├─ generator.py            # 提示词构建、DeepSeek 调用、JSON 解析
├─ compliance.py           # 合规检查引擎
├─ db.py                   # SQLite 初始化、演示商品导入、历史存取
├─ data/demo_products.json # 12 个合成演示商品
├─ rules/compliance_rules.json # 126 条规则 + 类目/子类目免责声明
├─ static/index.html       # 猫页工坊 · 宠康 AI 版前端
├─ tests/                  # pytest 单元测试
├─ eval/                   # 评测脚本与结果
├─ requirements.txt
├─ requirements-dev.txt
├─ pytest.ini
├─ .env.example
└─ .gitignore
```

## 演示数据与合规规则

### 演示商品（12 个）

- 宠物：宠物零食（冻干鸡肉粒 / 烘焙鸭肉干）、猫砂（原味豆腐 / 混合）、营养膏（猫用 / 犬用）
- 大健康：鱼油（原味 60 粒 / 柠檬味 90 粒）、按摩仪（颈椎 / 眼部）、代餐（高蛋白可可 / 高纤维抹茶）

所有商品都带明确“演示参数”“演示权益”，`proof` 为空。它们用于展示数据结构与合规检查，不代表真实商品。

### 合规规则（126 条）

| 范围 | 条数 | 典型命中 |
|---|---:|---|
| 通用 | 36 | 国家级、最佳、100%、销量第一、永久、零风险、已通过检测、权威认证 |
| 大健康 | 60 | 治疗、治愈、根治、降三高、防癌、减肥、燃脂、治疗颈椎病、治疗近视 |
| 宠物 | 30 | 治疗、替代兽药、皮肤病、消炎、抗菌、杀菌、驱虫、美毛、化毛 |

- `block` 89 条，`warn` 37 条；
- 商品级 `forbidden_claims` 在运行时按 `block` 合并（如“替代主粮”“除臭率99%”）；
- 输出为 `blocked`（有 block 命中）、`warning`（仅 warn 命中）、`passed`（无命中）；
- 页面底部固定展示类目、子类目和商品级免责声明。

## 测试与评测

### 单元测试

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

当前 **19 个测试**：

- 数据库：导入 12 个商品、子类目计数、JSON 字段解析、历史存取
- 合规：绝对化词、大健康疾病/功效词、宠物医疗词、商品级禁用词、虚构检测认证
- 生成器：提示词包含商品事实与禁用词、代码块 JSON 解析、缺失字段报错、假模型调用
- API：返回商品数量、生成与历史、违规输出返回 blocked、未知商品 404

测试使用临时 SQLite 与假模型，不依赖网络。

### 真实生成评测

```powershell
python eval\run_eval.py
```

评测内容：

- 对 12 个演示商品各真实调用一次 DeepSeek；
- 检查结构完整率（标题 ≤30 字、卖点 3～5 条、5 个指定模块、关键词 5～8 个）；
- 检查 block 合规命中率与疑似编造数字（使用商品资料中未出现的数字作为启发式检测）；
- 运行 9 条合规拦截回归用例（通用/宠物/大健康/虚构证明/正常文案）。

作者本机结果（`deepseek-chat`）：

| 指标 | 结果 |
|---|---|
| 商品生成通过 | 12 / 12 |
| 结构完整率 | 100% |
| 合规通过率（0 block） | 100% |
| 数字事实一致性 | 100% |
| 合规拦截回归用例 | 9 / 9 |
| 平均生成延迟 | 约 2.82 秒 |

结果文件：`eval/results.json`（包含每次生成的完整输出与命中词）。

> 说明：延迟受网络与 DeepSeek 负载影响；数字检查是正则启发式规则；合规检查是关键词匹配，不处理语义否定，真实场景仍需人工审核。

### 评测过程中的两个发现

1. **否定句误报**：有一次鱼油文案写了“不能代替药物治疗疾病”，其中的“治疗”被严格的 block 规则拦截。处理方式不是在合规引擎里放过否定句，而是在提示词中明确：正文禁止写免责声明，也禁止出现禁用词（包括否定句）；免责声明由页面统一展示。这样保持规则严格，也避免模型把安全提示混进营销正文。
2. **数字格式误报**：SQLite 价格是 `69.0`，模型文案写成 `¥69`，最初被数字一致性检查误判为“编造”。修复方式是按数值比较（`float`）而不是字符串比较。

## 设计取舍

- **为什么用 DeepSeek + JSON 结构**：需要稳定生成固定字段，后续才能渲染、保存、评测；提示词要求只输出合法 JSON，解析器再校验必要字段。
- **为什么用规则表而不是让模型自行判断合规**：规则可枚举、可测试、可复现；模型负责写文案，确定性的禁用词检查负责兜底。两者职责分离，避免“模型自己说合规”。
- **为什么 12 个演示商品全部 `proof_status=missing_demo`**：没有真实店铺就不伪造检测报告、认证和销量，把“证据不足时不能生成信任证明”作为项目的一部分。
- **为什么这个项目不用 RAG**：商品资料是固定且结构化的，提示词直接提供；规则是确定性匹配要求，不需要向量检索。与上一个客服项目形成对比：一个重 RAG/工具调用，一个重结构化生成与合规。
- **为什么保留旧版 `tianmao_code_v3.html`**：旧版是纯前端模板引擎，保留作为设计参考和离线基线；新项目单独新建，后端可接 DeepSeek，职责更清晰。

## 已知不足与后续计划

- [ ] **规则匹配是字符串级**：无法理解复杂语义和否定，存在误报/漏报可能；后续可接入语义模型辅助复核，但人工审核仍是必需。
- [ ] **演示数据规模有限**：只有 12 个合成商品、6 个子类目，没有真实店铺数据、图片素材与真实商品图。
- [ ] **图片/视觉部分未接 AI**：目前生成标题、卖点、文本模块和关键词；旧的图片提示词模块尚未接入新版页面。
- [ ] **无登录鉴权与限流**：本地学习项目，公开部署前需要加登录、API 限流和成本控制。
- [ ] **生成历史只读**：前端可回看历史，暂不支持编辑、重新生成对比和导出 Markdown。
- [ ] **正式部署**：目前本地运行，尚未部署公网（Render 免费方案需要信用卡验证）。
- [ ] **规则与法务**：规则表只是学习用示例，真实商业使用需按最新《广告法》《食品安全法》《宠物饲料管理办法》及平台规则复核。

## 免责声明

本项目为学习用途的演示作品，所有商品、品牌、参数、价格、权益与检测信息均为虚构演示数据；不构成真实商品信息、医疗建议、购买建议或广告合规审查意见。请勿将生成内容直接用于真实商业宣传。
