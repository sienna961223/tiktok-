from __future__ import annotations

from typing import Any

import pandas as pd


def build_competitor_analysis(
    sku_df: pd.DataFrame,
    posts_df: pd.DataFrame,
    creators_df: pd.DataFrame,
    config: dict[str, Any],
) -> dict[str, pd.DataFrame]:
    matrix = sku_df.copy()
    matrix["competitor_score"] = _score_competitors(matrix, config)
    matrix = matrix.sort_values(["competitor_score", "sales_units"], ascending=False)

    brand_summary = (
        sku_df.groupby("brand", as_index=False)
        .agg(
            sku_count=("product_name", "count"),
            categories=("category", lambda x: ", ".join(sorted(set(x)))),
            avg_price_thb=("price_thb", "mean"),
            min_price_thb=("price_thb", "min"),
            max_price_thb=("price_thb", "max"),
            sales_units=("sales_units", "sum"),
            revenue_thb=("revenue_thb", "sum"),
            avg_rating=("rating", "mean"),
            review_count=("review_count", "sum"),
            agent_count=("agent_count", "sum"),
            channel_coverage=("channel_coverage", "sum"),
        )
        .sort_values("revenue_thb", ascending=False)
    )

    direct = sku_df[sku_df["brand"].isin(config["analysis"]["direct_competitors"])].copy()
    direct_competitor_deep_dive = (
        direct.sort_values(["brand", "sales_units"], ascending=[True, False])
        if not direct.empty
        else pd.DataFrame(columns=sku_df.columns)
    )

    price_band_summary = (
        sku_df.groupby(["category", "price_band"], as_index=False)
        .agg(
            sku_count=("product_name", "count"),
            sales_units=("sales_units", "sum"),
            avg_price_thb=("price_thb", "mean"),
            revenue_thb=("revenue_thb", "sum"),
        )
        .sort_values(["category", "revenue_thb"], ascending=[True, False])
    )

    content_framework = (
        posts_df.groupby(["content_framework", "hook_type"], as_index=False)
        .agg(
            post_count=("post_id", "count"),
            avg_views=("views", "mean"),
            avg_engagement_rate=("engagement_rate", "mean"),
            total_interactions=("interactions", "sum"),
        )
        .sort_values(["avg_engagement_rate", "avg_views"], ascending=False)
    )

    creator_structure = (
        creators_df.groupby(["tier", "niche"], as_index=False)
        .agg(
            creator_count=("creator_id", "count"),
            avg_views=("avg_views", "mean"),
            avg_engagement_rate=("engagement_rate", "mean"),
            avg_live_frequency=("live_frequency_per_week", "mean"),
            avg_commission_pct=("affiliate_commission_pct", "mean"),
        )
        .sort_values(["avg_engagement_rate", "avg_views"], ascending=False)
    )

    launch_plan = build_launch_plan(
        sku_df=sku_df,
        content_framework=content_framework,
        creator_structure=creator_structure,
        target_brand=config["analysis"]["target_brand"],
    )

    return {
        "competitor_matrix": matrix,
        "brand_summary": brand_summary,
        "direct_competitor_deep_dive": direct_competitor_deep_dive,
        "price_band_summary": price_band_summary,
        "content_framework": content_framework,
        "creator_structure": creator_structure,
        "launch_plan": launch_plan,
    }


def _score_competitors(df: pd.DataFrame, config: dict[str, Any]) -> pd.Series:
    weights = config["analysis"]["score_weights"]
    score_parts = []
    for col, weight in weights.items():
        max_value = df[col].max()
        normalized = df[col] / max_value if max_value else 0
        score_parts.append(normalized * weight)
    return sum(score_parts).round(4)


def build_launch_plan(
    sku_df: pd.DataFrame,
    content_framework: pd.DataFrame,
    creator_structure: pd.DataFrame,
    target_brand: str,
) -> pd.DataFrame:
    target_skus = sku_df[sku_df["brand"].eq(target_brand)].copy()
    top_frameworks = content_framework.head(3)["content_framework"].tolist()
    top_creator_tiers = list(dict.fromkeys(creator_structure.head(5)["tier"].tolist()))[:3]

    rows = []
    for _, sku in target_skus.iterrows():
        rows.extend(
            [
                {
                    "phase": "30 days",
                    "focus": "入驻冷启动和基础成交验证",
                    "hero_sku": sku["product_name"],
                    "pricing_action": f"以 {int(sku['price_thb'])} THB 建立首发价格锚点",
                    "content_action": f"集中测试 {', '.join(top_frameworks)} 内容框架",
                    "creator_action": f"优先铺设 {', '.join(top_creator_tiers)} 达人种草与直播试卖",
                    "kpi": "完成首批素材、达人寄样、直播排期和首批评价沉淀",
                },
                {
                    "phase": "60 days",
                    "focus": "放大有效素材和达人组合",
                    "hero_sku": sku["product_name"],
                    "pricing_action": "围绕套装、优惠券和佣金做转化效率测试",
                    "content_action": "放大完播率和互动率最高的开头钩子",
                    "creator_action": "保留高 ROI 达人，补充 barber 和 lifestyle 垂类",
                    "kpi": "形成稳定短视频日更和周直播节奏",
                },
                {
                    "phase": "90 days",
                    "focus": "建立品类心智和复购机制",
                    "hero_sku": sku["product_name"],
                    "pricing_action": "拓展组合装，拉开入门款和利润款价格梯度",
                    "content_action": "沉淀湿热天气、通勤、约会、校园场景内容资产",
                    "creator_action": "签约高转化达人并建立 affiliate 分层激励",
                    "kpi": "形成主推 SKU、利润 SKU 和内容资产库",
                },
            ]
        )

    return pd.DataFrame(rows)
