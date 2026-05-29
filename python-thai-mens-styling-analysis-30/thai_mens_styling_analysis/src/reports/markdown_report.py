from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import pandas as pd


def write_markdown_report(
    output_path: Path,
    analysis_results: dict[str, pd.DataFrame],
    charts: dict[str, Path],
    root: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    focus_info = analysis_results["直接竞品基础信息"]
    focus = focus_info.iloc[0] if not focus_info.empty else {}
    monthly = analysis_results["月度趋势"]
    video_summary = analysis_results["内容框架总结"]
    creator_summary = analysis_results["达人结构总结"]

    md = [
        "# 泰国男士造型产品市场分析报告",
        "",
        "## 1. 研究范围与数据说明",
        _to_markdown(analysis_results["数据说明"]),
        "",
        "## 2. 市场大盘情况",
        _to_markdown(analysis_results["市场大盘"]),
        "",
        "## 3. 月度趋势节奏",
        _trend_text(monthly),
        "",
        "### 月度销售额趋势",
        _chart_image(charts.get("销售额趋势图"), output_path.parent),
        "",
        "### 月度销量趋势",
        _chart_image(charts.get("销量趋势图"), output_path.parent),
        "",
        "### 月度成交均价趋势",
        _chart_image(charts.get("月度成交均价趋势图"), output_path.parent),
        "",
        "### 月度短视频发布数量趋势",
        _chart_image(charts.get("短视频发布数量趋势图"), output_path.parent),
        "",
        "### 月度直播场次趋势",
        _chart_image(charts.get("直播场次趋势图"), output_path.parent),
        "",
        _to_markdown(monthly),
        "",
        "## 4. 竞品货盘、规格、价格段、销售代理横向对比",
        _to_markdown(analysis_results["竞品横向对比"]),
        "",
        "## 5. 直接竞品单链接深度拆解",
        "### 商品基础信息",
        _to_markdown(focus_info),
        "",
        "### 从上线时间至今的月度数据表",
        _to_markdown(analysis_results["直接竞品单链接拆解"]),
        "",
        "### 销售额趋势图",
        _chart_image(charts.get("销售额趋势图"), output_path.parent),
        "",
        "### 销量趋势图",
        _chart_image(charts.get("销量趋势图"), output_path.parent),
        "",
        "### 短视频发布数量趋势图",
        _chart_image(charts.get("短视频发布数量趋势图"), output_path.parent),
        "",
        "### 直播场次趋势图",
        _chart_image(charts.get("直播场次趋势图"), output_path.parent),
        "",
        _focus_judgement(monthly, focus),
        "",
        "## 6. 头部短视频内容框架拆解",
        _to_markdown(analysis_results["头部短视频内容框架"]),
        "",
        "### 内容框架总结",
        _to_markdown(video_summary),
        "",
        _video_takeaway(video_summary),
        "",
        "## 7. 达人结构拆解",
        _to_markdown(analysis_results["达人结构"]),
        "",
        "### 达人结构总结",
        _to_markdown(creator_summary),
        "",
        _creator_takeaway(creator_summary),
        "",
        "## 8. 我们的入驻机会",
        _to_markdown(analysis_results["入驻机会"]),
        "",
        "## 9. 打品规划",
        _to_markdown(analysis_results["打品规划"]),
        "",
        "## 10. 内容策略",
        _to_markdown(analysis_results["内容策略"]),
        "",
        "## 11. 30/60/90 天节奏拆解",
        _to_markdown(analysis_results["30-60-90天节奏"]),
        "",
        "## 12. 风险与数据限制",
        "- 当前版本保留 import_csv 模式，不执行真实爬虫，结论依赖 CSV 数据完整度。",
        "- 视频封面、人像照片、商品链接、视频链接当前在 Excel 中以 URL 形式保留。",
        "- 如果字段缺失、月份格式不统一、金额或销量非数字，请查看 `data/output/data_quality_report.xlsx`。",
        "- 汇率使用 `config.yaml` 中的 `exchange_rate.thb_to_cny`，真实财务口径需按业务确认汇率更新。",
    ]
    output_path.write_text("\n".join(md), encoding="utf-8")


def _to_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "_暂无数据。_"
    display_df = df.copy()
    for col in display_df.columns:
        if not pd.api.types.is_numeric_dtype(display_df[col]):
            continue
        if "占比" in col or "环比" in col:
            display_df[col] = display_df[col].map(lambda x: f"{x:.1%}")
        elif "评分" in col or "案例评分" in col:
            display_df[col] = display_df[col].map(lambda x: f"{x:.1f}")
        elif "建议价格" in col:
            display_df[col] = display_df[col].map(lambda x: f"{x:,.1f}")
        else:
            display_df[col] = display_df[col].map(lambda x: f"{x:,.0f}")
    return display_df.to_markdown(index=False)


def _chart_image(path: Optional[Path], report_dir: Path) -> str:
    if not path:
        return "_图表未生成。_"
    rel = path.relative_to(report_dir)
    return f"![{path.stem}]({rel.as_posix()})"


def _trend_text(monthly: pd.DataFrame) -> str:
    if monthly.empty:
        return "暂无月度趋势数据。"
    first = monthly.iloc[0]
    last = monthly.iloc[-1]
    return (
        f"聚焦商品从 {first['月份']} 到 {last['月份']}，销售额由 {first['销售额_泰铢']:,.0f} THB "
        f"增长至 {last['销售额_泰铢']:,.0f} THB，销量由 {first['销量']:,.0f} 件增长至 {last['销量']:,.0f} 件。"
    )


def _focus_judgement(monthly: pd.DataFrame, focus: Union[pd.Series, dict]) -> str:
    if monthly.empty:
        return "暂无直接竞品月度数据，无法判断起盘和放量节奏。"
    max_growth_idx = monthly["销售额环比"].idxmax()
    max_growth = monthly.loc[max_growth_idx]
    corr_video = _safe_corr(monthly["销售额_泰铢"], monthly["短视频月度发布数量"])
    corr_live = _safe_corr(monthly["销售额_泰铢"], monthly["直播月度场次"])
    return "\n".join(
        [
            "### 起盘节奏判断",
            f"- 上线时间：{focus.get('上线时间', '')}。早期月度销售额与短视频/直播供给同步爬升，说明起盘依赖持续内容供给。",
            "### 放量节点判断",
            f"- 最大销售额环比出现在 {max_growth['月份']}，环比为 {max_growth['销售额环比']:.1%}。",
            "### 内容/直播供给与销售变化关系",
            f"- 销售额与短视频发布数量相关系数约 {corr_video:.2f}，与直播场次相关系数约 {corr_live:.2f}。数值越接近 1，代表供给和销售变化越同步。",
        ]
    )


def _safe_corr(left: pd.Series, right: pd.Series) -> float:
    if len(left) < 2 or left.nunique() < 2 or right.nunique() < 2:
        return 0.0
    value = left.corr(right)
    return 0.0 if pd.isna(value) else float(value)


def _video_takeaway(summary: pd.DataFrame) -> str:
    if summary.empty:
        return "暂无内容框架总结。"
    sales = summary.sort_values("总销量", ascending=False).iloc[0]
    views = summary.sort_values("总曝光", ascending=False).iloc[0]
    return "\n".join(
        [
            f"- 最容易带销量的内容框架：{sales['内容框架分类']}。",
            f"- 最容易带曝光的内容框架：{views['内容框架分类']}。",
            f"- 高频钩子参考：{sales['高频开头钩子']}。",
            f"- 值得复用的展示形式：{sales['可复用展示形式']}。",
        ]
    )


def _creator_takeaway(summary: pd.DataFrame) -> str:
    if summary.empty:
        return "暂无达人结构总结。"
    top_sales = summary.sort_values("销售额_泰铢", ascending=False).iloc[0]
    return "\n".join(
        [
            f"- 销售额贡献最高的达人层级：{top_sales['达人层级']}。",
            "- 冷启动铺量优先 KOC 和 Micro KOL，成本可控、内容密度高。",
            "- 放量阶段优先 Mid KOL 和 Top KOL，用爆款素材扩大触达。",
            f"- 优先合作达人类型：{top_sales['代表人设']}。",
        ]
    )
