from __future__ import annotations

from typing import Any

import pandas as pd


NUMERIC_COLUMNS = {
    "products_raw": [
        "容量_g",
        "件数",
        "原价_泰铢",
        "促销价_泰铢",
        "成交均价_泰铢",
        "销量",
        "销售额_泰铢",
        "销售额_人民币",
        "评论数",
        "评分",
        "库存",
    ],
    "focus_link_monthly": [
        "销售额_泰铢",
        "销售额_人民币",
        "销量",
        "成交均价_泰铢",
        "日均销量",
        "日均销售额_泰铢",
        "短视频月度发布数量",
        "直播月度场次",
    ],
    "top_videos": ["排名", "总销量", "总曝光", "总互动", "点赞数", "评论数", "分享数"],
    "creators": ["粉丝量", "akuma销售额", "人民币", "发布条数"],
}


def clean_all(datasets: dict[str, pd.DataFrame], config: dict[str, Any]) -> dict[str, pd.DataFrame]:
    rate = float(config["exchange_rate"]["thb_to_cny"])
    cleaned = {name: _clean_frame(name, df.copy()) for name, df in datasets.items()}

    cleaned["products_raw"] = enrich_products(cleaned["products_raw"], rate)
    cleaned["focus_link_monthly"] = enrich_focus_monthly(cleaned["focus_link_monthly"], rate)
    cleaned["top_videos"] = enrich_top_videos(cleaned["top_videos"], int(config["report"]["top_video_count"]))
    cleaned["creators"] = enrich_creators(cleaned["creators"], rate)
    return cleaned


def _clean_frame(name: str, df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [str(col).strip() for col in df.columns]
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
    for col in NUMERIC_COLUMNS.get(name, []):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", "", regex=False), errors="coerce").fillna(0)
    return df


def enrich_products(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if df.empty:
        return df
    df["销售额_泰铢"] = df["销售额_泰铢"].where(df["销售额_泰铢"].gt(0), df["成交均价_泰铢"] * df["销量"])
    df["销售额_人民币"] = df["销售额_人民币"].where(df["销售额_人民币"].gt(0), df["销售额_泰铢"] * rate)
    df["价格段"] = df["价格段"].where(df["价格段"].astype(str).str.strip().ne(""), df["成交均价_泰铢"].apply(_price_band))
    return df


def enrich_focus_monthly(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if df.empty:
        return df
    df["销售额_泰铢"] = df["销售额_泰铢"].where(df["销售额_泰铢"].gt(0), df["成交均价_泰铢"] * df["销量"])
    df["销售额_人民币"] = df["销售额_人民币"].where(df["销售额_人民币"].gt(0), df["销售额_泰铢"] * rate)
    df["日均销量"] = df["日均销量"].where(df["日均销量"].gt(0), df["销量"] / 30)
    df["日均销售额_泰铢"] = df["日均销售额_泰铢"].where(df["日均销售额_泰铢"].gt(0), df["销售额_泰铢"] / 30)
    df = df.sort_values("月份")
    return df


def enrich_top_videos(df: pd.DataFrame, top_count: int) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.sort_values(["总曝光", "总销量"], ascending=False).head(top_count).copy()
    max_sales = df["总销量"].max() or 1
    max_views = df["总曝光"].max() or 1
    max_interactions = df["总互动"].max() or 1
    df["案例评分"] = (
        df["总销量"] / max_sales * 50 + df["总曝光"] / max_views * 30 + df["总互动"] / max_interactions * 20
    ).round(1)
    df["视频数据"] = (
        "销量 "
        + df["总销量"].map(lambda x: f"{x:,.0f}")
        + " / 曝光 "
        + df["总曝光"].map(lambda x: f"{x:,.0f}")
        + " / 互动 "
        + df["总互动"].map(lambda x: f"{x:,.0f}")
    )
    return df


def enrich_creators(df: pd.DataFrame, rate: float) -> pd.DataFrame:
    if df.empty:
        return df
    df["人民币"] = df["人民币"].where(df["人民币"].gt(0), df["akuma销售额"] * rate)
    df["达人层级"] = df["粉丝量"].apply(_creator_tier)
    return df


def _price_band(price: float) -> str:
    if price < 150:
        return "低价"
    if price < 300:
        return "大众价"
    if price < 600:
        return "高端价"
    return "高奢价"


def _creator_tier(followers: float) -> str:
    if followers < 10000:
        return "KOC"
    if followers < 100000:
        return "Micro KOL"
    if followers < 500000:
        return "Mid KOL"
    return "Top KOL"
