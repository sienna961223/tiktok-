import base64
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


# =========================
# 0. 配置区
# =========================

DEFAULT_VISION_MODEL = "gpt-4.1-mini"
DEFAULT_MINIMAX_MODEL = "MiniMax-M2.7"
DEFAULT_MINIMAX_BASE_URL = "https://api.minimax.io/v1"
PASTE_COMPONENT_DIR = Path(__file__).parent / "paste_component"
BRAND_VISUAL_PATH = Path(__file__).parent / "assets" / "brand_visual.jpg"

# 后续可以把真实脚本框架沉淀到这里，推荐逻辑只引用 key，不直接写死脚本文案。
SCRIPT_FRAMEWORK_LIBRARY: Dict[str, str] = {
    "hair_makeover": "发型改造类脚本",
    "before_after": "前后对比类脚本",
    "handsome_scene": "帅气出门/约会/上班场景类脚本",
    "tutorial": "教程型脚本",
    "hard_conversion": "强转化脚本",
    "pain_point": "痛点种草脚本",
    "offer": "价格机制/优惠利益点脚本",
    "soft_seed": "内容种草/轻软广脚本",
    "persona_insert": "人设植入型脚本",
    "product_explain": "产品讲解型脚本",
    "usage_review": "使用体验/测评型脚本",
}


# =========================
# 1. 数据结构
# =========================

@dataclass
class CreatorMetrics:
    total_gmv: float = 0
    short_video_gmv: float = 0
    live_gmv: float = 0
    avg_views_28d: int = 0
    followers_growth_28d: int = 0
    followers_count: int = 0
    confidence: float = 0
    notes: str = ""


@dataclass
class FaceProfile:
    hair_length_ok: bool = False
    can_do_hairstyle: bool = False
    good_facial_features: bool = False
    fits_vn_th_aesthetic: bool = False
    handsome_clean: bool = False
    confidence: float = 0
    notes: str = ""


@dataclass
class EvaluationResult:
    worth_collaboration: bool
    cooperation_type: str
    price_range: str
    package_suggestion: str
    script_types: List[str]
    reasons: List[str]
    risks: List[str]
    final_score: int


@dataclass
class ImageInput:
    data: bytes
    type: str
    name: str = "pasted-image.png"

    def getvalue(self) -> bytes:
        return self.data


class MetricsVisionResult(BaseModel):
    total_gmv: float = Field(0, description="总带货 GMV，尽量换算或识别为人民币数值。")
    short_video_gmv: float = Field(0, description="短视频 GMV，尽量换算或识别为人民币数值。")
    live_gmv: float = Field(0, description="直播 GMV，尽量换算或识别为人民币数值。")
    avg_views_28d: int = Field(0, description="近28天视频平均播放量。")
    followers_growth_28d: int = Field(0, description="近28天涨粉数。")
    followers_count: int = Field(0, description="粉丝数。")
    confidence: float = Field(0, ge=0, le=1, description="识别置信度，0 到 1。")
    notes: str = Field("", description="识别备注，包含未识别字段、币种不确定、截图模糊等问题。")


class FaceVisionResult(BaseModel):
    hair_length_ok: bool = Field(False, description="头发长度是否足以展示发泥/发蜡/定型喷雾效果。")
    can_do_hairstyle: bool = Field(False, description="从可见发型状态判断是否具备做造型和展示造型的条件。")
    good_facial_features: bool = Field(False, description="出镜是否清爽自然、面部展示是否适合近景产品内容。")
    fits_vn_th_aesthetic: bool = Field(False, description="是否符合越南/泰国男士造型内容常见审美风格，不推断身份或族裔。")
    handsome_clean: bool = Field(False, description="整体是否帅气、干净、适合展示男士造型产品。")
    confidence: float = Field(0, ge=0, le=1, description="判断置信度，0 到 1。")
    notes: str = Field("", description="人像判断备注，例如照片角度、遮挡、光线、发型可见度。")


# =========================
# 2. AI Vision 解析函数
# =========================

def get_secret_value(name: str) -> str:
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.getenv(name, "")


def image_bytes_to_data_url(image_bytes: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"


def brand_visual_data_url() -> str:
    if not BRAND_VISUAL_PATH.exists():
        return ""
    return image_bytes_to_data_url(BRAND_VISUAL_PATH.read_bytes(), "image/jpeg")


def pasted_value_to_image(value: Optional[Dict]) -> Optional[ImageInput]:
    if not value or not value.get("dataUrl"):
        return None
    data_url = value["dataUrl"]
    header, encoded = data_url.split(",", 1)
    mime_type = header.replace("data:", "").split(";")[0] or "image/png"
    file_ext = mime_type.split("/")[-1].replace("jpeg", "jpg")
    return ImageInput(
        data=base64.b64decode(encoded),
        type=mime_type,
        name=f"{value.get('slot', 'pasted')}.{file_ext}",
    )


def paste_image_slot(slot: str, label: str, help_text: str):
    value = paste_image_component(
        slot=slot,
        label=label,
        helpText=help_text,
        key=f"paste_{slot}",
        default=None,
    )
    return pasted_value_to_image(value)


def build_openai_client(api_key: str, base_url: Optional[str] = None):
    from openai import OpenAI

    if not api_key:
        raise RuntimeError("未填写 API Key，已保留人工修改入口。")
    if base_url:
        return OpenAI(api_key=api_key, base_url=base_url)
    return OpenAI(api_key=api_key)


def extract_json_object(text: str) -> Dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("AI 返回内容不是可解析的 JSON。")
        return json.loads(match.group(0))


def parse_metrics_payload(payload: Dict) -> CreatorMetrics:
    parsed = MetricsVisionResult.model_validate(payload)
    return CreatorMetrics(
        total_gmv=max(parsed.total_gmv, 0),
        short_video_gmv=max(parsed.short_video_gmv, 0),
        live_gmv=max(parsed.live_gmv, 0),
        avg_views_28d=max(parsed.avg_views_28d, 0),
        followers_growth_28d=max(parsed.followers_growth_28d, 0),
        followers_count=max(parsed.followers_count, 0),
        confidence=parsed.confidence,
        notes=parsed.notes,
    )


def parse_face_payload(payload: Dict) -> FaceProfile:
    parsed = FaceVisionResult.model_validate(payload)
    return FaceProfile(
        hair_length_ok=parsed.hair_length_ok,
        can_do_hairstyle=parsed.can_do_hairstyle,
        good_facial_features=parsed.good_facial_features,
        fits_vn_th_aesthetic=parsed.fits_vn_th_aesthetic,
        handsome_clean=parsed.handsome_clean,
        confidence=parsed.confidence,
        notes=parsed.notes,
    )


def parse_metrics_with_openai_responses(
    image_bytes: bytes,
    mime_type: str,
    model: str,
    api_key: str,
) -> CreatorMetrics:
    client = build_openai_client(api_key)
    data_url = image_bytes_to_data_url(image_bytes, mime_type)

    response = client.responses.parse(
        model=model,
        temperature=0,
        input=[
            {
                "role": "system",
                "content": (
                    "你是 TikTok Shop 达人数据截图 OCR 分析助手。"
                    "只提取截图中真实可见的数据，不要编造。"
                    "如果截图里出现 K/M/万/千等单位，要换算成完整数字。"
                    "如果字段币种不是人民币或无法确认币种，请尽量保留可见数值，并在 notes 中说明。"
                    "字段缺失时返回 0，并在 notes 中列出缺失项。"
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "请从这张达人数据截图中识别以下字段：总带货 GMV、短视频 GMV、直播 GMV、"
                            "近28天视频平均播放量、近28天涨粉数、粉丝数。"
                            "输出必须严格匹配结构化字段。"
                        ),
                    },
                    {
                        "type": "input_image",
                        "image_url": data_url,
                        "detail": "high",
                    },
                ],
            },
        ],
        text_format=MetricsVisionResult,
    )

    return parse_metrics_payload(response.output_parsed.model_dump())


def parse_metrics_with_chat_vision(
    image_bytes: bytes,
    mime_type: str,
    model: str,
    api_key: str,
    base_url: str,
) -> CreatorMetrics:
    client = build_openai_client(api_key, base_url)
    data_url = image_bytes_to_data_url(image_bytes, mime_type)
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "你是 TikTok Shop 达人数据截图 OCR 分析助手。只提取截图中真实可见的数据，不要编造。"
                    "如果截图里出现 K/M/万/千等单位，要换算成完整数字。"
                    "只返回 JSON，不要 Markdown。JSON 字段必须包含：total_gmv, short_video_gmv, live_gmv, "
                    "avg_views_28d, followers_growth_28d, followers_count, confidence, notes。"
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "请识别这张达人数据截图里的关键字段。缺失字段返回 0，并在 notes 说明。",
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": data_url},
                    },
                ],
            },
        ],
    )
    content = response.choices[0].message.content or "{}"
    return parse_metrics_payload(extract_json_object(content))


def analyze_face_with_openai_responses(
    image_bytes: bytes,
    mime_type: str,
    model: str,
    api_key: str,
) -> FaceProfile:
    client = build_openai_client(api_key)
    data_url = image_bytes_to_data_url(image_bytes, mime_type)

    response = client.responses.parse(
        model=model,
        temperature=0,
        input=[
            {
                "role": "system",
                "content": (
                    "你是男士造型品达人适配度分析助手。"
                    "只能基于照片中可见的头发、发型、清爽度、出镜状态、造型展示潜力做判断。"
                    "不要识别人物身份，不要推断国籍、族裔、宗教、年龄等敏感属性。"
                    "所谓符合越南/泰国审美，只能理解为是否适合当地男士造型品短视频常见的清爽、自然、"
                    "会打理、适合展示发型变化的内容风格。"
                    "如果照片遮挡、模糊、不是人像或头发不可见，请保守返回 false 并写入 notes。"
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "请判断这个达人是否适合男士发泥、发蜡、定型喷雾等造型品内容，"
                            "返回头发长度、造型能力、面部出镜、市场审美风格、帅气干净程度等结构化字段。"
                        ),
                    },
                    {
                        "type": "input_image",
                        "image_url": data_url,
                        "detail": "high",
                    },
                ],
            },
        ],
        text_format=FaceVisionResult,
    )

    return parse_face_payload(response.output_parsed.model_dump())


def analyze_face_with_chat_vision(
    image_bytes: bytes,
    mime_type: str,
    model: str,
    api_key: str,
    base_url: str,
) -> FaceProfile:
    client = build_openai_client(api_key, base_url)
    data_url = image_bytes_to_data_url(image_bytes, mime_type)
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "你是男士造型品达人适配度分析助手。只能基于照片中可见的头发、发型、清爽度、"
                    "出镜状态、造型展示潜力做判断。不要识别人物身份，不要推断国籍、族裔、宗教、年龄等敏感属性。"
                    "所谓符合越南/泰国审美，只能理解为是否适合当地男士造型品短视频常见的清爽、自然、会打理、"
                    "适合展示发型变化的内容风格。只返回 JSON，不要 Markdown。JSON 字段必须包含："
                    "hair_length_ok, can_do_hairstyle, good_facial_features, fits_vn_th_aesthetic, "
                    "handsome_clean, confidence, notes。"
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "请判断这个达人是否适合男士发泥、发蜡、定型喷雾等造型品内容。",
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": data_url},
                    },
                ],
            },
        ],
    )
    content = response.choices[0].message.content or "{}"
    return parse_face_payload(extract_json_object(content))


def parse_metrics_from_image(
    image_file,
    provider: str,
    model: str,
    api_key: str,
    base_url: str = "",
) -> CreatorMetrics:
    if image_file is None:
        return CreatorMetrics()
    if provider == "openai_responses":
        return parse_metrics_with_openai_responses(image_file.getvalue(), image_file.type, model, api_key)
    return parse_metrics_with_chat_vision(image_file.getvalue(), image_file.type, model, api_key, base_url)


def analyze_face_from_image(
    image_file,
    provider: str,
    model: str,
    api_key: str,
    base_url: str = "",
) -> FaceProfile:
    if image_file is None:
        return FaceProfile()
    if provider == "openai_responses":
        return analyze_face_with_openai_responses(image_file.getvalue(), image_file.type, model, api_key)
    return analyze_face_with_chat_vision(image_file.getvalue(), image_file.type, model, api_key, base_url)


# =========================
# 3. 报价与合作判断逻辑
# =========================

def calculate_price_and_score(
    metrics: CreatorMetrics,
    face: FaceProfile,
    has_similar_product: bool,
    has_explosive_case: bool,
) -> Tuple[int, List[str], List[str], int]:
    base_price = 50
    price = base_price
    score = 0
    reasons = []
    risks = []

    def tier_bonus(value: float, tiers: List[Tuple[float, int]]) -> Tuple[int, float]:
        matched_bonus = 0
        matched_threshold = 0
        for threshold, bonus in tiers:
            if value >= threshold:
                matched_bonus = bonus
                matched_threshold = threshold
        return matched_bonus, matched_threshold

    gmv_bonus, gmv_threshold = tier_bonus(
        metrics.short_video_gmv,
        [
            (10000, 10),
            (200000, 20),
            (400000, 40),
            (800000, 60),
            (1000000, 80),
            (1500000, 100),
            (2000000, 150),
            (3000000, 200),
            (5000000, 250),
        ],
    )
    if gmv_bonus:
        price += gmv_bonus
        score += gmv_bonus
        reasons.append(f"短视频 GMV 达到 {gmv_threshold:,.0f} 元以上，按新规则加 {gmv_bonus} 元。")
    else:
        risks.append("短视频 GMV 低于 1 万人民币，带货能力暂不明显。")

    if metrics.avg_views_28d < 500:
        score -= 30
        risks.append("近28天平均播放量低于 500，原则上不建议付费合作。")

    views_bonus, views_threshold = tier_bonus(
        metrics.avg_views_28d,
        [
            (5000, 30),
            (10000, 50),
            (20000, 70),
            (30000, 100),
            (50000, 150),
        ],
    )
    if views_bonus:
        price += views_bonus
        score += views_bonus
        reasons.append(f"近28天平均播放量达到 {views_threshold:,.0f} 以上，按新规则加 {views_bonus} 元。")

    growth_bonus, growth_threshold = tier_bonus(
        metrics.followers_growth_28d,
        [
            (500, 20),
            (1000, 30),
            (3000, 50),
            (5000, 70),
            (10000, 100),
            (20000, 200),
            (50000, 300),
        ],
    )
    if growth_bonus:
        price += growth_bonus
        score += growth_bonus
        reasons.append(f"近28天涨粉达到 {growth_threshold:,.0f} 以上，按新规则加 {growth_bonus} 元。")

    followers_bonus, followers_threshold = tier_bonus(
        metrics.followers_count,
        [
            (100000, 20),
            (500000, 30),
            (1000000, 50),
            (3000000, 70),
            (5000000, 100),
        ],
    )
    if followers_bonus:
        price += followers_bonus
        score += followers_bonus
        reasons.append(f"粉丝数达到 {followers_threshold:,.0f} 以上，按新规则加 {followers_bonus} 元。")

    face_bonus = 0

    face_items = [
        (face.hair_length_ok, "头发长度合格，适合展示男士造型产品。"),
        (face.can_do_hairstyle, "达人具备做造型的基础条件。"),
        (face.good_facial_features, "出镜状态较好，适合近景展示。"),
        (face.fits_vn_th_aesthetic, "人像风格适合越南/泰国男士造型品内容。"),
        (face.handsome_clean, "人像帅气干净，适合男士造型品。"),
    ]

    if not face.hair_length_ok:
        risks.append("头发长度可能不适合做造型展示。")

    for is_selected, reason in face_items:
        if is_selected:
            face_bonus += 10
            reasons.append(f"{reason} 人像项加 10 元。")

    price += face_bonus
    score += face_bonus

    if has_similar_product:
        price += 50
        score += 50
        reasons.append("达人带过类似造型产品，有相关品类经验。")

    if has_explosive_case:
        price += 100
        score += 100
        reasons.append("达人带过类似产品且有爆单经验，可以容忍部分账号数据偏弱。")
        if not has_similar_product:
            risks.append("勾选了爆单经验，但未勾选带过类似产品，请人工确认信息是否矛盾。")

    price = min(price, 1500)
    return price, reasons, risks, score


def get_price_range(price: int, metrics: CreatorMetrics, has_explosive_case: bool) -> str:
    if metrics.avg_views_28d < 500 and not has_explosive_case:
        return "建议纯佣合作，不建议支付坑位费"

    if metrics.short_video_gmv < 10000 and not has_explosive_case:
        return "建议纯佣合作，或 0-50 元测试"

    if price <= 80:
        return "50-80 元/条"
    if price <= 150:
        return "80-150 元/条"
    if price <= 300:
        return "150-300 元/条"
    if price <= 500:
        return "300-500 元/条"
    if price <= 800:
        return "500-800 元/条"
    if price <= 1000:
        return "800-1000 元/条"
    if price <= 1200:
        return "1000-1200 元/条"
    return "1200-1500 元/条，接近上限建议人工复核"


def recommend_scripts(
    metrics: CreatorMetrics,
    face: FaceProfile,
    has_similar_product: bool,
    has_explosive_case: bool,
) -> List[str]:
    scripts = []

    face_good = (
        face.hair_length_ok
        and face.can_do_hairstyle
        and (face.good_facial_features or face.handsome_clean)
    )

    strong_sales = metrics.short_video_gmv >= 200000 or has_explosive_case
    high_views = metrics.avg_views_28d >= 10000
    weak_sales = metrics.short_video_gmv < 10000

    if face_good:
        scripts.extend([
            f"{SCRIPT_FRAMEWORK_LIBRARY['hair_makeover']}：展示使用前后变化，突出造型效果。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['before_after']}：出门前头发塌、使用后变精神。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['tutorial']}：教用户如何抓发、定型、维持一整天。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['handsome_scene']}：约会、上班、出门拍照前快速做造型。",
        ])

    if strong_sales:
        scripts.extend([
            f"{SCRIPT_FRAMEWORK_LIBRARY['hard_conversion']}：直接讲产品卖点、价格机制、使用效果和购买理由。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['pain_point']}：针对头发塌、油、没型、维持时间短等问题切入。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['offer']}：突出限时价格、组合装、优惠券和下单理由。",
        ])

    if high_views and weak_sales:
        scripts.extend([
            f"{SCRIPT_FRAMEWORK_LIBRARY['soft_seed']}：降低广告感，用日常内容自然植入产品。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['persona_insert']}：围绕达人生活方式、穿搭、变帅过程植入。",
        ])

    if not face_good and (metrics.short_video_gmv >= 10000 or has_similar_product):
        scripts.extend([
            f"{SCRIPT_FRAMEWORK_LIBRARY['product_explain']}：重点讲使用方法、质地、定型效果。",
            f"{SCRIPT_FRAMEWORK_LIBRARY['usage_review']}：对比普通发蜡/发泥，展示真实使用体验。",
        ])

    if not scripts:
        scripts.append("基础测试脚本：低成本测试达人内容表现，建议先纯佣或低坑位费合作。")

    return list(dict.fromkeys(scripts))


def evaluate_creator(
    metrics: CreatorMetrics,
    face: FaceProfile,
    has_similar_product: bool,
    has_explosive_case: bool,
) -> EvaluationResult:
    price, reasons, risks, score = calculate_price_and_score(
        metrics,
        face,
        has_similar_product,
        has_explosive_case,
    )

    price_range = get_price_range(price, metrics, has_explosive_case)

    if metrics.avg_views_28d < 500 and not has_explosive_case:
        worth = False
        cooperation_type = "不建议付费合作"
    elif metrics.short_video_gmv < 10000 and not has_explosive_case:
        worth = False
        cooperation_type = "建议纯佣或低价测试"
    elif score >= 80:
        worth = True
        cooperation_type = "建议优先合作"
    elif score >= 45:
        worth = True
        cooperation_type = "可以合作，但建议控制报价"
    else:
        worth = False
        cooperation_type = "谨慎合作，建议纯佣测试"

    if score >= 80 and metrics.avg_views_28d >= 1000:
        package_suggestion = "建议多条打包合作，例如 2-3 条短视频组合测试。"
    elif has_explosive_case:
        package_suggestion = "可以谈多条打包，但建议先确认过往爆单视频类型是否可复制。"
    else:
        package_suggestion = "建议先单条测试，不建议一开始多条打包。"

    scripts = recommend_scripts(
        metrics,
        face,
        has_similar_product,
        has_explosive_case,
    )

    return EvaluationResult(
        worth_collaboration=worth,
        cooperation_type=cooperation_type,
        price_range=price_range,
        package_suggestion=package_suggestion,
        script_types=scripts,
        reasons=reasons,
        risks=risks,
        final_score=score,
    )


# =========================
# 4. Streamlit 页面
# =========================

st.set_page_config(
    page_title="TikTok 达人账号价值评估看板",
    layout="wide",
)

paste_image_component = components.declare_component(
    "paste_image_component",
    path=str(PASTE_COMPONENT_DIR),
)

st.markdown(
    """
    <style>
    :root {
        --brand-black: #050505;
        --brand-ink: #191b1f;
        --brand-muted: #6d737c;
        --brand-green: #7dff4b;
        --brand-yellow: #ffe94a;
        --brand-blue: #6e7ff7;
        --brand-line: #dfe3e7;
        --brand-surface: #f7f8f5;
    }
    .stApp {
        background:
            linear-gradient(180deg, #f8faf6 0%, #eef1ee 100%);
        color: var(--brand-ink);
    }
    .block-container {
        padding-top: 1.25rem;
        max-width: 1480px;
    }
    section[data-testid="stSidebar"] {
        background: #0b0c0d;
        color: white;
        border-right: 1px solid #262a2d;
    }
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] span {
        color: rgba(255,255,255,.82) !important;
    }
    .brand-hero {
        display: grid;
        grid-template-columns: minmax(0, 1.35fr) minmax(340px, .65fr);
        gap: 24px;
        align-items: stretch;
        background: var(--brand-black);
        color: #fff;
        padding: 34px 38px;
        border-radius: 0;
        border: 1px solid #101214;
        margin-bottom: 28px;
        overflow: hidden;
        position: relative;
    }
    .brand-hero:before {
        content: "";
        position: absolute;
        left: 0;
        top: 0;
        bottom: 0;
        width: 8px;
        background: var(--brand-green);
    }
    .brand-eyebrow {
        color: var(--brand-green);
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 0;
        margin-bottom: 14px;
        text-transform: uppercase;
    }
    .brand-title {
        font-size: clamp(42px, 5vw, 76px);
        line-height: .96;
        font-weight: 900;
        letter-spacing: 0;
        margin: 0 0 18px 0;
    }
    .brand-title span {
        color: var(--brand-green);
    }
    .brand-subtitle {
        max-width: 780px;
        color: rgba(255,255,255,.78);
        font-size: 17px;
        line-height: 1.55;
        margin: 0;
    }
    .brand-stats {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 14px;
        align-content: end;
    }
    .brand-side {
        display: grid;
        gap: 16px;
        align-content: stretch;
    }
    .brand-visual {
        min-height: 230px;
        border: 1px solid rgba(255,255,255,.2);
        background: #151719;
        overflow: hidden;
    }
    .brand-visual img {
        width: 100%;
        height: 100%;
        min-height: 230px;
        object-fit: cover;
        display: block;
    }
    .brand-stat {
        border-top: 1px solid rgba(255,255,255,.26);
        padding-top: 14px;
        min-height: 86px;
    }
    .brand-stat strong {
        display: block;
        color: var(--brand-green);
        font-size: 28px;
        line-height: 1.1;
        font-weight: 900;
    }
    .brand-stat small {
        display: block;
        color: rgba(255,255,255,.72);
        font-size: 13px;
        margin-top: 7px;
    }
    .brand-stat.yellow strong {
        color: var(--brand-yellow);
    }
    .upload-title {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        gap: 12px;
        margin-top: 8px;
        margin-bottom: 8px;
    }
    .upload-title h3 {
        font-size: 24px;
        margin: 0;
        font-weight: 850;
        color: #15171a;
    }
    .upload-title span {
        color: var(--brand-muted);
        font-size: 13px;
        white-space: nowrap;
    }
    div[data-testid="stFileUploaderDropzone"] {
        background: #ffffff;
        border: 1px solid var(--brand-line);
        border-radius: 8px;
        min-height: 86px;
        box-shadow: 0 10px 30px rgba(11, 15, 18, .05);
    }
    div[data-testid="stFileUploaderDropzone"]:hover {
        border-color: #7ea968;
    }
    .stButton > button {
        background: var(--brand-black);
        color: #fff;
        border: 1px solid var(--brand-black);
        border-radius: 8px;
        font-weight: 800;
        min-height: 46px;
    }
    .stButton > button:hover {
        background: #101214;
        border-color: var(--brand-green);
        color: var(--brand-green);
    }
    div[data-testid="stMetric"] {
        background: #fff;
        border: 1px solid var(--brand-line);
        border-radius: 8px;
        padding: 16px 18px;
        box-shadow: 0 10px 30px rgba(11, 15, 18, .05);
    }
    h2, h3 {
        letter-spacing: 0;
    }
    @media (max-width: 900px) {
        .brand-hero {
            grid-template-columns: 1fr;
            padding: 28px 24px;
        }
        .brand-visual {
            min-height: 180px;
        }
        .brand-visual img {
            min-height: 180px;
        }
        .brand-stats {
            grid-template-columns: 1fr 1fr;
        }
        .upload-title {
            display: block;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

brand_image_url = brand_visual_data_url()
brand_visual_html = ""
if brand_image_url:
    brand_visual_html = f'<div class="brand-visual"><img src="{brand_image_url}" alt="MAKE SENSE 男士造型品视觉" /></div>'

st.markdown(
    f"""
    <div class="brand-hero">
        <div>
            <div class="brand-eyebrow">MAKE SENSE · MEN'S STYLING · BD DECISION BOARD</div>
            <h1 class="brand-title">TikTok 达人<br><span>价值评估看板</span></h1>
            <p class="brand-subtitle">
                面向越南/泰国男士造型品达人筛选：用截图识别、视觉适配、品类经验和报价规则，
                帮 BD 更稳定地判断合作价值、报价区间和脚本方向。
            </p>
        </div>
        <div class="brand-side">
            {brand_visual_html}
            <div class="brand-stats">
                <div class="brand-stat"><strong>50 RMB</strong><small>越南市场单条测试基础价</small></div>
                <div class="brand-stat"><strong>10K GMV</strong><small>有效带货达人门槛</small></div>
                <div class="brand-stat"><strong>28D</strong><small>播放、涨粉、活跃表现窗口</small></div>
                <div class="brand-stat yellow"><strong>Script Fit</strong><small>按人像与销售能力推荐脚本</small></div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.subheader("AI Vision 设置")
    provider_label = st.selectbox(
        "AI 服务商",
        options=[
            "MiniMax Token Plan / OpenAI-compatible",
            "OpenAI Vision / Responses API",
        ],
        help="MiniMax Token Plan key 建议选择 MiniMax；OpenAI API key 建议选择 OpenAI。",
    )
    provider = "openai_responses" if provider_label.startswith("OpenAI") else "chat_vision"
    default_key_name = "OPENAI_API_KEY" if provider == "openai_responses" else "MINIMAX_API_KEY"
    default_model = DEFAULT_VISION_MODEL if provider == "openai_responses" else DEFAULT_MINIMAX_MODEL
    api_key = st.text_input(
        "API Key",
        value="",
        type="password",
        help=f"只在当前页面会话中使用。也可以通过环境变量 {default_key_name} 配置。",
    )
    api_key = api_key or get_secret_value(default_key_name)
    vision_model = st.text_input(
        "Vision/识别模型",
        value=os.getenv("OPENAI_VISION_MODEL" if provider == "openai_responses" else "MINIMAX_MODEL", default_model),
    )
    base_url = ""
    if provider == "chat_vision":
        base_url = st.text_input(
            "OpenAI-compatible Base URL",
            value=os.getenv("MINIMAX_BASE_URL", DEFAULT_MINIMAX_BASE_URL),
        )
        st.caption("MiniMax 官方 OpenAI-compatible 地址通常是 https://api.minimax.io/v1。")
    api_ready = bool(api_key)
    if api_ready:
        st.success("已填写 API Key")
    else:
        st.warning("未填写 API Key，将无法自动解析，但可以手动填写。")
    if provider == "chat_vision":
        st.caption("如果 MiniMax 当前套餐不支持在 Chat Completions 里直接传图片，页面会提示失败；人工修改入口仍可继续使用。")

left_col, right_col = st.columns(2)

with left_col:
    st.markdown(
        '<div class="upload-title"><h3>截图 1：达人数据</h3><span>复制截图后可直接粘贴</span></div>',
        unsafe_allow_html=True,
    )
    pasted_data_image = paste_image_slot(
        "data_metrics",
        "粘贴达人数据截图",
        "点击此区域后按 Cmd/Ctrl + V；也支持把图片拖进来。",
    )
    data_upload = st.file_uploader(
        "或从本地选择达人数据截图",
        type=["png", "jpg", "jpeg", "webp"],
        key="data_image",
    )
    data_image = pasted_data_image or data_upload

    parsed_metrics = CreatorMetrics()
    if data_image:
        st.image(data_image.getvalue(), caption="达人数据截图", use_container_width=True)
        with st.spinner("正在识别达人数据..."):
            try:
                parsed_metrics = parse_metrics_from_image(data_image, provider, vision_model, api_key, base_url)
                st.success(f"数据识别完成，置信度：{parsed_metrics.confidence:.0%}")
                if parsed_metrics.notes:
                    st.caption(parsed_metrics.notes)
            except Exception as exc:
                st.warning(f"自动识别失败：{exc}")

with right_col:
    st.markdown(
        '<div class="upload-title"><h3>截图 2：达人人像</h3><span>适合从飞书/浏览器直接复制</span></div>',
        unsafe_allow_html=True,
    )
    pasted_face_image = paste_image_slot(
        "creator_face",
        "粘贴达人人像照片",
        "点击此区域后按 Cmd/Ctrl + V；也支持把图片拖进来。",
    )
    face_upload = st.file_uploader(
        "或从本地选择达人人像照片",
        type=["png", "jpg", "jpeg", "webp"],
        key="face_image",
    )
    face_image = pasted_face_image or face_upload

    parsed_face = FaceProfile()
    if face_image:
        st.image(face_image.getvalue(), caption="达人人像照片", use_container_width=True)
        with st.spinner("正在判断人像条件..."):
            try:
                parsed_face = analyze_face_from_image(face_image, provider, vision_model, api_key, base_url)
                st.success(f"人像判断完成，置信度：{parsed_face.confidence:.0%}")
                if parsed_face.notes:
                    st.caption(parsed_face.notes)
            except Exception as exc:
                st.warning(f"自动判断失败：{exc}")

st.divider()

st.subheader("确认或修改达人关键数据")

metric_col1, metric_col2, metric_col3 = st.columns(3)

with metric_col1:
    total_gmv = st.number_input(
        "总带货 GMV（人民币）",
        min_value=0.0,
        value=float(parsed_metrics.total_gmv),
        step=1000.0,
    )

    short_video_gmv = st.number_input(
        "短视频 GMV（人民币）",
        min_value=0.0,
        value=float(parsed_metrics.short_video_gmv),
        step=1000.0,
    )

with metric_col2:
    live_gmv = st.number_input(
        "直播 GMV（人民币）",
        min_value=0.0,
        value=float(parsed_metrics.live_gmv),
        step=1000.0,
    )

    avg_views_28d = st.number_input(
        "近28天视频平均播放量",
        min_value=0,
        value=int(parsed_metrics.avg_views_28d),
        step=100,
    )

with metric_col3:
    followers_growth_28d = st.number_input(
        "近28天涨粉数",
        min_value=0,
        value=int(parsed_metrics.followers_growth_28d),
        step=100,
    )

    followers_count = st.number_input(
        "粉丝数",
        min_value=0,
        value=int(parsed_metrics.followers_count),
        step=1000,
    )

st.subheader("确认人像条件")

face_col1, face_col2, face_col3 = st.columns(3)

with face_col1:
    hair_length_ok = st.checkbox(
        "头发长度合格，能展示造型",
        value=parsed_face.hair_length_ok,
    )

    can_do_hairstyle = st.checkbox(
        "会做造型",
        value=parsed_face.can_do_hairstyle,
    )

with face_col2:
    good_facial_features = st.checkbox(
        "五官/出镜状态适合近景展示",
        value=parsed_face.good_facial_features,
    )

    fits_vn_th_aesthetic = st.checkbox(
        "适合越南/泰国男士造型内容风格",
        value=parsed_face.fits_vn_th_aesthetic,
    )

with face_col3:
    handsome_clean = st.checkbox(
        "帅气、干净、适合男士造型品",
        value=parsed_face.handsome_clean,
    )

    face_notes = st.text_area(
        "人像备注",
        value=parsed_face.notes,
        height=90,
    )

st.subheader("品类经验")

exp_col1, exp_col2 = st.columns(2)

with exp_col1:
    has_similar_product = st.checkbox("是否带过类似造型产品")

with exp_col2:
    has_explosive_case = st.checkbox("是否带过类似产品且有爆单经验")

metrics = CreatorMetrics(
    total_gmv=total_gmv,
    short_video_gmv=short_video_gmv,
    live_gmv=live_gmv,
    avg_views_28d=avg_views_28d,
    followers_growth_28d=followers_growth_28d,
    followers_count=followers_count,
    confidence=parsed_metrics.confidence,
    notes=parsed_metrics.notes,
)

face = FaceProfile(
    hair_length_ok=hair_length_ok,
    can_do_hairstyle=can_do_hairstyle,
    good_facial_features=good_facial_features,
    fits_vn_th_aesthetic=fits_vn_th_aesthetic,
    handsome_clean=handsome_clean,
    confidence=parsed_face.confidence,
    notes=face_notes,
)

st.divider()

if st.button("生成达人评估报告", type="primary"):
    result = evaluate_creator(
        metrics,
        face,
        has_similar_product,
        has_explosive_case,
    )

    st.header("评估结果")

    result_col1, result_col2, result_col3 = st.columns(3)

    with result_col1:
        st.metric("合作判断", "值得合作" if result.worth_collaboration else "谨慎/不建议")

    with result_col2:
        st.metric("合作类型", result.cooperation_type)

    with result_col3:
        st.metric("综合评分", result.final_score)

    st.subheader("合理报价区间")
    st.success(result.price_range)

    st.subheader("多条打包建议")
    st.info(result.package_suggestion)

    st.subheader("推荐脚本类型")
    for script in result.script_types:
        st.write(f"- {script}")

    st.subheader("加分原因")
    if result.reasons:
        for reason in result.reasons:
            st.write(f"- {reason}")
    else:
        st.write("暂无明显加分项。")

    st.subheader("风险提示")
    if result.risks:
        for risk in result.risks:
            st.warning(risk)
    else:
        st.write("暂无明显风险。")

    if metrics.notes or face.notes:
        st.subheader("AI 解析备注")
        if metrics.notes:
            st.write(f"- 数据截图：{metrics.notes}")
        if face.notes:
            st.write(f"- 人像照片：{face.notes}")
