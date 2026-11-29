
"""Download and synchronize NYC taxi source data."""

import calendar
import re
from datetime import datetime
from pathlib import Path

import click
import requests
from rich.console import Console
from rich.table import Table

from taxiflow.config import Config


class Downloader:
    """Synchronize taxi zone and trip data into configured local paths."""

    def __init__(self, config: Config | None = None) -> None:
        """Initialize the downloader with explicit or loaded configuration."""
        self.config = config or Config.load()
        self.console = Console()

    def as_of_parser(self, as_of: str) -> list[str]:
        """
        Accepts:
            - 'YYYY'       (e.g. '2025' -> ['2025-01', ..., '2025-12'])
            - 'MM-YYYY'    (e.g. '03-2025' -> ['2025-01', '2025-02', '2025-03'])
            - 'DD-MM-YYYY' (e.g. '10-12-2025' -> ['2025-01', ..., '2025-12'])
        Returns list of 'YYYY-MM' strings from Jan of that year up to the target month.
        """
        as_of = as_of.strip()
        if re.fullmatch(r"\d{4}", as_of):
            year, end_month = int(as_of), 12
        elif re.fullmatch(r"\d{1,2}-\d{4}", as_of):
            m_str, y_str = as_of.split("-")
            year, end_month = int(y_str), int(m_str)
        elif re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}", as_of):
            d_str, m_str, y_str = as_of.split("-")
            day, end_month, year = int(d_str), int(m_str), int(y_str)
            max_day = calendar.monthrange(year, end_month)[1]
            if not (1 <= day <= max_day):
                raise click.BadParameter(f"Invalid calendar day in '{as_of}'.")
        else:
            raise click.BadParameter("Use DD-MM-YYYY, MM-YYYY, or YYYY.")

        if not (1 <= end_month <= 12):
            raise click.BadParameter(f"Month must be 1–12 (got {end_month}).")

        now = datetime.now()
        if year == now.year and end_month > now.month:
            end_month = now.month
        elif year > now.year:
            raise click.BadParameter(f"Year {year} is in the future.")

        return [f"{year}-{m:02d}" for m in range(1, end_month + 1)]

    def download_file(
        self,
        url: str,
        dest: Path,
        dry_run: bool = False,
    ) -> bool:
        """Download one file to disk, or preview the operation in dry-run mode."""
        if dry_run:
            table = Table(title="Download Plan")
            table.add_column("Action", style="cyan")
            table.add_column("File", style="white")
            table.add_row("Would download", dest.name)
            self.console.print(table)
            return True

        dest.parent.mkdir(parents=True, exist_ok=True)
        # Download to a partial file first so an interrupted transfer does not replace valid data.
        tmp_dest = dest.with_suffix(dest.suffix + ".tmp")

        try:
            with requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                stream=True,
                timeout=self.config.downloads.request_timeout_sec,
            ) as resp:
                if resp.status_code in (403, 404):
                    self.console.print(
                        f"[yellow]Skipping {dest.name} "
                        "(not yet published by NYC TLC)[/yellow]"
                    )
                    return False
                resp.raise_for_status()
                with open(tmp_dest, "wb") as f:
                    for chunk in resp.iter_content(
                        chunk_size=self.config.downloads.chunk_size_bytes
                    ):
                        f.write(chunk)
            tmp_dest.replace(dest)  # Atomic replacement avoids partially written parquet files.
            size_mb = dest.stat().st_size / (1024 * 1024)
            self.console.print(
                f"[green]Downloaded[/green] {dest} ({size_mb:.2f} MB)"
            )
            return True
        except Exception as exc:
            if tmp_dest.exists():
                tmp_dest.unlink()
            self.console.print(
                f"[red]Failed downloading {url}: {exc}[/red]"
            )
            return False

    def sync_zones(self, dry_run: bool = False) -> bool:
        """Synchronize the NYC taxi zone lookup seed."""
        return self.download_file(
            self.config.sources.zone_url,
            self.config.paths.seed_zone_path,
            dry_run=dry_run,
        )

    def sync_trips_as_of(
        self,
        as_of: str,
        dry_run: bool = False,
    ) -> str:
        """Replace trip parquet files through the requested month."""
        months = self.as_of_parser(as_of)
        effective_as_of = months[-1]
        # Capture existing files before changing state so dry-run and real-run planning agree.
        filenames = [
            f"{self.config.downloads.file_prefix}{ym}.parquet"
            for ym in months
        ]
        existing_files = self._existing_trip_files()

        if dry_run:
            table = Table(title=f"Taxi Trip Download Plan (As-of {effective_as_of})")
            table.add_column("Action", style="cyan")
            table.add_column("File", style="white")
            table.add_column("Details", style="dim")
            if existing_files:
                for path in existing_files:
                    table.add_row("Would remove", path.name, "Existing trip data")
            else:
                table.add_row("Clean", "-", "No matching files found")
            for filename in filenames:
                table.add_row("Would download", filename, "Taxi trip data")
            self.console.print(table)
            return effective_as_of

        self.console.print(f"[cyan]Target Parquet months:[/cyan] {', '.join(months)}")
        for path in existing_files:
            path.unlink()
        if existing_files:
            self.console.print(
                f"[yellow]Removed {len(existing_files)} existing trip Parquet file(s).[/yellow]"
            )

        for ym in months:
            filename = f"{self.config.downloads.file_prefix}{ym}.parquet"
            self.download_file(
                f"{self.config.sources.trip_base_url}/{filename}",
                self.config.paths.raw_data_dir / filename,
            )
        return effective_as_of

    def _existing_trip_files(self) -> list[Path]:
        raw_data_dir = self.config.paths.raw_data_dir
        if not raw_data_dir.is_dir():
            return []

        prefix = self.config.downloads.file_prefix
        return sorted(
            path
            for path in raw_data_dir.iterdir()
            if path.is_file()
            and path.name.startswith(prefix)
            and (
                path.name.endswith(".parquet")
                or path.name.endswith(".parquet.tmp")
            )
        )
