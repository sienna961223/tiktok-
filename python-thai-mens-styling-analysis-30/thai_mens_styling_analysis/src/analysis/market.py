from __future__ import annotations

import pandas as pd


def build_market_analysis(market_df: pd.DataFrame, social_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    market_summary = pd.DataFrame(
        [
            {
                "total_gmv_thb": market_df["gmv_thb"].sum(),
                "total_units_sold": market_df["units_sold"].sum(),
                "weighted_avg_price_thb": _weighted_average(
                    market_df, value_col="avg_price_thb", weight_col="units_sold"
                ),
                "avg_search_index": market_df["search_index"].mean(),
            }
        ]
    )

    category_summary = (
        market_df.groupby("category", as_index=False)
        .agg(
            gmv_thb=("gmv_thb", "sum"),
            units_sold=("units_sold", "sum"),
            avg_search_index=("search_index", "mean"),
            avg_price_thb=("avg_price_thb", "mean"),
        )
        .sort_values("gmv_thb", ascending=False)
    )
    category_summary["gmv_share"] = category_summary["gmv_thb"] / category_summary["gmv_thb"].sum()

    platform_summary = (
        market_df.groupby("platform", as_index=False)
        .agg(gmv_thb=("gmv_thb", "sum"), units_sold=("units_sold", "sum"), avg_search_index=("search_index", "mean"))
        .sort_values("gmv_thb", ascending=False)
    )
    platform_summary["gmv_share"] = platform_summary["gmv_thb"] / platform_summary["gmv_thb"].sum()

    monthly_trend = (
        market_df.groupby("month", as_index=False)
        .agg(gmv_thb=("gmv_thb", "sum"), units_sold=("units_sold", "sum"), avg_search_index=("search_index", "mean"))
        .sort_values("month")
    )
    monthly_trend["gmv_mom_growth"] = monthly_trend["gmv_thb"].pct_change().fillna(0)
    monthly_trend["units_mom_growth"] = monthly_trend["units_sold"].pct_change().fillna(0)

    social_rhythm = (
        social_df.groupby(["week", "category"], as_index=False)
        .agg(
            short_video_count=("short_video_count", "sum"),
            live_count=("live_count", "sum"),
            avg_live_hours=("avg_live_hours", "mean"),
            estimated_gmv_thb=("estimated_gmv_thb", "sum"),
        )
        .sort_values(["week", "estimated_gmv_thb"], ascending=[True, False])
    )

    return {
        "market_summary": market_summary,
        "category_summary": category_summary,
        "platform_summary": platform_summary,
        "monthly_trend": monthly_trend,
        "social_rhythm": social_rhythm,
    }


def _weighted_average(df: pd.DataFrame, value_col: str, weight_col: str) -> float:
    total_weight = df[weight_col].sum()
    if total_weight == 0:
        return 0.0
    return float((df[value_col] * df[weight_col]).sum() / total_weight)
