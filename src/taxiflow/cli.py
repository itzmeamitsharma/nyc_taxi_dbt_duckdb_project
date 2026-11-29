"""Command-line interface for the taxiflow data pipeline."""

from datetime import datetime
from pathlib import Path
import subprocess
import sys

import click
from rich.console import Console
from taxiflow.auditor import Auditor
from taxiflow.config import Config
from taxiflow.downloader import Downloader
from taxiflow.notifier import Notifier
from taxiflow.runner import Runner

console = Console()
downloader = Downloader()
runner = Runner()
auditor = Auditor()


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx: click.Context) -> None:
    """NYC Taxi Data Engineering & dbt Pipeline CLI."""
    config = Config.load()
    global downloader
    # Reinitialize the downloader so the CLI uses loaded YAML and environment settings.
    downloader = Downloader(config)
    ctx.obj = config
    if ctx.invoked_subcommand is None:
        downloader.sync_zones()


@cli.command()
@click.option("--as-of", default=None, help="Download Yellow Taxi Parquet files through a date (DD-MM-YYYY, MM-YYYY, or YYYY; defaults to the current month)")
@click.option("--full-refresh", is_flag=True, help="Execute dbt build with --full-refresh")
@click.option("--select", default=None, help="Specific dbt selector (e.g. +fct_trips)")
@click.option("--no-email", is_flag=True, help="Skip sending the SMTP email report")
@click.option("--dry-run", is_flag=True, help="Preview actions without downloading or modifying data")
@click.option("--invoke-dashboard", is_flag=True, help="Invoke the Streamlit dashboard")
@click.option("--static-run", is_flag=True, help="Skip all downloads and run with files already in the repository")
@click.option("--profile-dir", default=None, help="Directory containing the dbt profiles.yml file")
@click.pass_obj
def run(
    config: Config,
    as_of: str | None,
    full_refresh: bool,
    select: str | None,
    no_email: bool,
    dry_run: bool,
    invoke_dashboard: bool,
    static_run: bool,
    profile_dir: str | None,
) -> None:
    """Sync inputs and execute dbt build, or use existing repository files with --static-run."""
    downloader.config = config
    if static_run:
        as_of = "local repository data"
        console.print("[cyan]Static run:[/cyan] using existing repository files; downloads skipped.")
    else:
        downloader.sync_zones(dry_run=dry_run)
        as_of = as_of or datetime.now().strftime("%m-%Y")
        as_of = downloader.sync_trips_as_of(as_of, dry_run=dry_run)

    success, duration = runner.run(
        full_refresh=full_refresh,
        select=select,
        dry_run=dry_run,
        profile_dir=profile_dir,
    )
    if dry_run:
        console.print(f"[cyan]Pipeline data through:[/cyan] {as_of}")
        return

    summary = auditor.collect_audit_report(config.paths)

    notifier = Notifier(config)
    notifier.print_cli_report(summary, success, duration, as_of)

    if not no_email:
        notifier.send_email_report(summary, success, duration, as_of)

    if invoke_dashboard:
        dashboard_app = Path(__file__).resolve().parent / "dashboard" / "app.py"
        console.print("\n[bold cyan]Launching Streamlit dashboard...[/bold cyan]")
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", str(dashboard_app)],
            check=True,
        )
