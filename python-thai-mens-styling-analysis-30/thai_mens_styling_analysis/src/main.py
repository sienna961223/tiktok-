from __future__ import annotations

import argparse
from pathlib import Path

from src.analysis.business import build_analysis, select_focus_link
from src.data_cleaning import clean_all
from src.reports.charts import generate_charts
from src.reports.excel_report import write_excel_report
from src.reports.markdown_report import write_markdown_report
from src.utils.io import ensure_output_dirs, load_config, load_csv_inputs, project_root_from_config
from src.validation import ensure_input_templates, validate_inputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="泰国男士造型产品市场分析")
    parser.add_argument("--config", default="config.yaml", help="YAML 配置文件路径")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config_path = Path(args.config)
    root = project_root_from_config(config_path)
    config = load_config(config_path)

    if config.get("mode") != "import_csv":
        raise ValueError("当前版本仅支持 import_csv 模式，暂不执行真实爬虫。")

    ensure_output_dirs(config, root)
    preflight_issues = ensure_input_templates(config, root)
    datasets = load_csv_inputs(config, root)

    quality_path = root / config["paths"]["data_quality_report"]
    quality_df = validate_inputs(datasets, config, quality_path, preflight_issues)
    blocking = quality_df[quality_df["问题类型"].isin(["文件缺失", "数据为空", "字段缺失", "配置缺失"])]
    if not blocking.empty:
        print(f"发现阻塞性数据质量问题，请查看：{quality_path}")
        return

    cleaned = clean_all(datasets, config)
    analysis_results = build_analysis(cleaned, config)
    focus_df = select_focus_link(cleaned["focus_link_monthly"], config)

    chart_dir = root / config["report"]["chart_output_dir"]
    charts = generate_charts(focus_df, chart_dir)

    excel_path = root / config["paths"]["output_excel"]
    markdown_path = root / config["paths"]["output_markdown"]
    write_excel_report(excel_path, analysis_results)
    write_markdown_report(markdown_path, analysis_results, charts, root)

    print("分析完成。")
    print(f"Excel 报告：{excel_path}")
    print(f"Markdown 报告：{markdown_path}")
    print(f"图表目录：{chart_dir}")
    print(f"数据质量报告：{quality_path}")


if __name__ == "__main__":
    main()
