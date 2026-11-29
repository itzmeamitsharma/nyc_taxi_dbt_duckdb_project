"""Run dbt builds and report their outcomes."""

from datetime import datetime
from pathlib import Path
import subprocess
from rich.console import Console

class Runner:
    """Execute dbt commands from the repository's analytics project."""

    def __init__(self) -> None:
        """Initialize the dbt runner output console."""
        self.console = Console()

    def run(
        self,
        full_refresh: bool = False,
        select: str | None = None,
        dry_run: bool = False,
        profile_dir: str | None = None,
    ) -> tuple[bool, float]:
        """Build the dbt project and return success status and elapsed seconds."""
        project_dir = Path("analytics").resolve()
        cmd = ["dbt", "build"]
        cmd.extend(["--project-dir", str(project_dir)])
        if profile_dir is not None:
            cmd.extend(["--profiles-dir", profile_dir])
        if full_refresh:
            cmd.append("--full-refresh")
        if select:
            cmd.extend(["--select", select])

        if dry_run:
            self.console.print(f"[dim][DRY-RUN] Would execute: {' '.join(cmd)}[/dim]")
            return True, 0.0

        self.console.print(f"\n[bold cyan]Executing:[/bold cyan] {' '.join(cmd)}\n")
        start = datetime.now()
        build_proc = subprocess.run(cmd, capture_output=False, cwd=project_dir)
        duration = round((datetime.now() - start).total_seconds(), 2)

        # Refresh manifest metadata after the build so auditing uses the latest dbt artifacts.
        parse_cmd = ["dbt", "parse", "--project-dir", str(project_dir)]
        if profile_dir is not None:
            parse_cmd.extend(["--profiles-dir", profile_dir])
        subprocess.run(
            parse_cmd,
            capture_output=True,
            cwd=project_dir,
        )
        return build_proc.returncode == 0, duration
