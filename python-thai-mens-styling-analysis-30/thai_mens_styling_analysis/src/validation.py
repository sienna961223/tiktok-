from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Union
from urllib.parse import urlparse

import pandas as pd


REQUIRED_COLUMNS = {
    "products_raw": [
        "平台",
        "品牌",
        "店铺名",
        "商品名称",
        "商品链接",
        "类目",
        "子类目",
        "规格",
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
        "核心卖点",
        "价格段",
        "采集日期",
    ],
    "focus_link_monthly": [
        "竞品名称",
        "品牌",
        "平台",
        "商品链接",
        "商品名称",
        "上线时间",
        "月份",
        "销售额_泰铢",
        "销售额_人民币",
        "销量",
        "成交均价_泰铢",
        "日均销量",
        "日均销售额_泰铢",
        "短视频月度发布数量",
        "直播月度场次",
    ],
    "top_videos": [
        "排名",
        "视频链接",
        "视频封面",
        "视频时长",
        "达人昵称",
        "达人id",
        "总销量",
        "总曝光",
        "总互动",
        "点赞数",
        "评论数",
        "分享数",
        "内容框架分类",
        "开头3秒钩子",
        "中段展示形式",
        "收尾号召",
        "代表性原因",
        "备注",
    ],
    "creators": [
        "达人昵称",
        "达人id",
        "粉丝量",
        "人像照片",
        "akuma销售额",
        "人民币",
        "发布条数",
        "达人性别",
        "人设定位",
        "粉丝男性占比",
        "粉丝核心年龄",
        "内容类型",
        "备注",
    ],
}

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


def ensure_input_templates(config: dict[str, Any], root: Path) -> list[dict[str, str]]:
    input_dir = root / config["paths"]["input_dir"]
    input_dir.mkdir(parents=True, exist_ok=True)
    issues = []
    for dataset_name, filename in config["files"].items():
        path = input_dir / filename
        if not path.exists():
            pd.DataFrame(columns=REQUIRED_COLUMNS[dataset_name]).to_csv(path, index=False, encoding="utf-8-sig")
            issues.append(
                {
                    "数据表": filename,
                    "问题类型": "文件缺失",
                    "问题说明": "已自动生成空模板，请补充真实业务数据后重新运行。",
                    "字段": "",
                    "行号": "",
                }
            )
    return issues


def validate_inputs(
    datasets: dict[str, pd.DataFrame],
    config: dict[str, Any],
    output_path: Path,
    preflight_issues: Optional[list[dict[str, str]]] = None,
) -> pd.DataFrame:
    issues = list(preflight_issues or [])

    if not config.get("exchange_rate", {}).get("thb_to_cny"):
        issues.append(_issue("config.yaml", "配置缺失", "汇率 exchange_rate.thb_to_cny 必须存在。", "exchange_rate.thb_to_cny"))

    for dataset_name, required_cols in REQUIRED_COLUMNS.items():
        df = datasets.get(dataset_name, pd.DataFrame())
        filename = config["files"].get(dataset_name, dataset_name)
        if df.empty:
            issues.append(_issue(filename, "数据为空", "文件存在但没有数据行，请补充真实业务数据后重新运行。", ""))
        missing = [col for col in required_cols if col not in df.columns]
        for col in missing:
            issues.append(_issue(filename, "字段缺失", f"缺少必填字段：{col}", col))

        for col in NUMERIC_COLUMNS.get(dataset_name, []):
            if col in df.columns:
                invalid = df[col].astype(str).str.strip().ne("") & pd.to_numeric(df[col], errors="coerce").isna()
                for idx in df[invalid].index.tolist():
                    issues.append(_issue(filename, "数字格式错误", f"{col} 必须是数字。", col, idx + 2))

    _validate_month(datasets, config, issues)
    _validate_urls(datasets, config, issues)

    quality_df = pd.DataFrame(issues)
    if quality_df.empty:
        quality_df = pd.DataFrame(
            [
                {
                    "数据表": "全部",
                    "问题类型": "无",
                    "问题说明": "当前输入数据通过基础质量检查。",
                    "字段": "",
                    "行号": "",
                }
            ]
        )
    write_quality_report(output_path, quality_df)
    return quality_df


def write_quality_report(output_path: Path, quality_df: pd.DataFrame) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        quality_df.to_excel(writer, sheet_name="数据质量问题", index=False)
        ws = writer.sheets["数据质量问题"]
        for col_cells in ws.columns:
            width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in col_cells)
            ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 14), 60)


def _validate_month(datasets: dict[str, pd.DataFrame], config: dict[str, Any], issues: list[dict[str, str]]) -> None:
    df = datasets.get("focus_link_monthly", pd.DataFrame())
    if "月份" not in df.columns:
        return
    invalid = ~df["月份"].astype(str).str.match(r"^\d{4}-\d{2}$", na=False)
    invalid = invalid & df["月份"].astype(str).str.strip().ne("")
    for idx in df[invalid].index.tolist():
        issues.append(_issue(config["files"]["focus_link_monthly"], "月份格式错误", "月份必须使用 YYYY-MM，例如 2024-01。", "月份", idx + 2))


def _validate_urls(datasets: dict[str, pd.DataFrame], config: dict[str, Any], issues: list[dict[str, str]]) -> None:
    url_checks = {
        "products_raw": ["商品链接"],
        "focus_link_monthly": ["商品链接"],
        "top_videos": ["视频链接", "视频封面"],
        "creators": ["人像照片"],
    }
    for dataset_name, columns in url_checks.items():
        df = datasets.get(dataset_name, pd.DataFrame())
        filename = config["files"].get(dataset_name, dataset_name)
        for col in columns:
            if col not in df.columns:
                continue
            for idx, value in df[col].items():
                text = str(value).strip()
                if text and not _is_url(text):
                    issues.append(_issue(filename, "URL格式提醒", f"{col} 建议填写 http/https URL。", col, idx + 2))


def _is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _issue(table: str, issue_type: str, message: str, field: str, row: Union[int, str] = "") -> dict[str, str]:
    return {"数据表": table, "问题类型": issue_type, "问题说明": message, "字段": field, "行号": str(row)}
