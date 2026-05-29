from __future__ import annotations

from pathlib import Path
from typing import Any, Union

import pandas as pd
import yaml


def load_config(config_path: Union[str, Path]) -> dict[str, Any]:
    path = Path(config_path)
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def project_root_from_config(config_path: Union[str, Path]) -> Path:
    return Path(config_path).resolve().parent


def load_csv_inputs(config: dict[str, Any], root: Path) -> dict[str, pd.DataFrame]:
    input_dir = root / config["paths"]["input_dir"]
    datasets: dict[str, pd.DataFrame] = {}

    for dataset_name, filename in config["files"].items():
        file_path = input_dir / filename
        if not file_path.exists():
            raise FileNotFoundError(f"Missing input file for {dataset_name}: {file_path}")
        datasets[dataset_name] = pd.read_csv(file_path, dtype=str).fillna("")

    return datasets


def ensure_output_dirs(config: dict[str, Any], root: Path) -> None:
    for key in ("output_excel", "output_markdown", "data_quality_report"):
        (root / config["paths"][key]).parent.mkdir(parents=True, exist_ok=True)
    (root / config["report"]["chart_output_dir"]).mkdir(parents=True, exist_ok=True)
