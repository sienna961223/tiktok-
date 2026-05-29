from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill


SHEETS = [
    "数据说明",
    "市场大盘",
    "月度趋势",
    "竞品横向对比",
    "直接竞品单链接拆解",
    "头部短视频内容框架",
    "达人结构",
    "入驻机会",
    "打品规划",
    "内容策略",
    "30-60-90天节奏",
]


def write_excel_report(output_path: Path, analysis_results: dict[str, pd.DataFrame]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name in SHEETS:
            df = analysis_results.get(sheet_name, pd.DataFrame())
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            _format_sheet(writer.sheets[sheet_name])

        if "直接竞品基础信息" in analysis_results:
            analysis_results["直接竞品基础信息"].to_excel(writer, sheet_name="直接竞品基础信息", index=False)
            _format_sheet(writer.sheets["直接竞品基础信息"])
        if "内容框架总结" in analysis_results:
            analysis_results["内容框架总结"].to_excel(writer, sheet_name="内容框架总结", index=False)
            _format_sheet(writer.sheets["内容框架总结"])
        if "达人结构总结" in analysis_results:
            analysis_results["达人结构总结"].to_excel(writer, sheet_name="达人结构总结", index=False)
            _format_sheet(writer.sheets["达人结构总结"])


def _format_sheet(ws) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            header = ws.cell(row=1, column=cell.column).value or ""
            if isinstance(cell.value, (int, float)):
                if "人民币" in str(header):
                    cell.number_format = u'¥#,##0'
                elif "泰铢" in str(header) or "THB" in str(header) or "价格" in str(header) or "销售额" in str(header):
                    cell.number_format = u'#,##0 "THB"'
                elif "占比" in str(header) or "环比" in str(header):
                    cell.number_format = "0.0%"
                else:
                    cell.number_format = "#,##0"

    for col_cells in ws.columns:
        max_length = max(len(str(cell.value)) if cell.value is not None else 0 for cell in col_cells)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max(max_length + 2, 12), 55)
    ws.freeze_panes = "A2"
