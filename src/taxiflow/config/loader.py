"""Load taxiflow settings from YAML and environment variables."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import yaml

from ..dto.path_config import PathConfig
from ..dto.smtp_config import SmtpConfig
from ..dto.source_config import SourceConfig
from ..dto.download_config import DownloadConfig


@dataclass(frozen=True)
class Config:
    """Aggregate application configuration loaded from files and environment."""

    paths: PathConfig = field(default_factory=PathConfig)
    sources: SourceConfig = field(default_factory=SourceConfig)
    downloads: DownloadConfig = field(default_factory=DownloadConfig)
    smtp: SmtpConfig = field(default_factory=SmtpConfig)

    @classmethod
    def load(cls, config_path: str = "config.yml", env_path: str = ".env") -> "Config":
        """Load YAML settings and apply matching environment variable overrides."""
        # 1. Load .env variables into os.environ if present
        env_file = Path(env_path)
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                if line.strip() and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    # setdefault preserves explicit process environment values.
                    os.environ.setdefault(k.strip(), v.strip())

        # 2. Load YAML settings from config.yml if present
        raw_cfg: dict = {}
        cfg_file = Path(config_path)
        if not cfg_file.exists() and config_path == "config.yml":
            package_config = Path(__file__).parent / "config.yml"
            if package_config.exists():
                cfg_file = package_config
        if cfg_file.exists():
            raw_cfg = yaml.safe_load(cfg_file.read_text()) or {}

        paths_yaml = raw_cfg.get("paths", {})
        sources_yaml = raw_cfg.get("sources", {})
        smtp_yaml = raw_cfg.get("smtp", {})
        downloads_yaml = raw_cfg.get("downloads", {})

        # 3. Merge YAML defaults with environment variable overrides
        return cls(
            paths=PathConfig(
                duckdb_path=Path(os.getenv("DUCKDB_PATH", paths_yaml.get("duckdb_path", "nyc_taxi_dbt.duckdb"))),
                seed_zone_path=Path(paths_yaml.get("seed_zone_path", "seeds/taxi_zone_lookup.csv")),
                raw_data_dir=Path(paths_yaml.get("raw_data_dir", "data/raw")),
                run_results_path=Path(paths_yaml.get("run_results_path", "target/run_results.json")),
                dbt_manifest_path=Path(paths_yaml.get("dbt_manifest_path", "target/manifest.json")),
            ),
            sources=SourceConfig(
                zone_url=sources_yaml.get("zone_url"),
                trip_base_url=sources_yaml.get("trip_base_url"),
            ),
            downloads=DownloadConfig(
                file_prefix=downloads_yaml.get("file_prefix", "yellow_tripdata_"),
                request_timeout_sec=int(downloads_yaml.get("request_timeout_sec", 60)),
                chunk_size_bytes=int(downloads_yaml.get("chunk_size_bytes", 8192)),
            ),
            smtp=SmtpConfig(
                host=os.getenv("SMTP_HOST", smtp_yaml.get("host", "localhost")),
                port=int(os.getenv("SMTP_PORT", smtp_yaml.get("port", 1025))),
                user=os.getenv("SMTP_USER", ""),
                password=os.getenv("SMTP_PASS", ""),
                recipient=os.getenv(
                    "ALERT_RECIPIENT",
                    smtp_yaml.get("recipient", "dev@localhost"),
                ),
            ),
        )
