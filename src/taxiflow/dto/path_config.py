"""Filesystem path configuration data."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PathConfig:
    """Local paths used by downloads, dbt outputs, and warehouse access."""

    duckdb_path: Path
    seed_zone_path: Path
    raw_data_dir: Path
    run_results_path: Path
    dbt_manifest_path: Path

