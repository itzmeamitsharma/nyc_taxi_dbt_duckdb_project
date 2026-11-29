"""Render pipeline summaries for the terminal and SMTP email."""

from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
import smtplib
from rich.console import Console
from rich.table import Table
from taxiflow.config import Config
from taxiflow.dto.audit.audit_report import AuditReport
from taxiflow.dto.audit.node_result import NodeResult
from taxiflow.dto.smtp_config import SmtpConfig


class Notifier:
    """Present pipeline reports in the CLI and optional HTML email."""

    def __init__(self, settings: Config | SmtpConfig | None = None):
        """Initialize the notifier with application or SMTP settings."""
        if settings is None:
            settings = Config.load()
        self.settings = settings.smtp if isinstance(settings, Config) else settings
        self.console = Console()

    def print_cli_report(
        self,
        summary: AuditReport,
        success: bool,
        duration: float,
        as_of: str,
    ) -> None:
        """Print a formatted terminal summary of pipeline resources and tests."""
        # Test nodes are summarized separately so they do not clutter the resource table.
        badge = "[bold green]SUCCESS[/bold green]" if success else "[bold red]FAILED[/bold red]"
        self.console.print(
            f"\nPipeline Status: {badge} | Duration: {duration}s "
            f"| ID: {summary.invocation_id} | As-of: {as_of}\n"
        )

        table = Table(title="taxiflow Execution & Audit Summary")
        table.add_column("Layer", style="cyan")
        table.add_column("Name", style="white")
        table.add_column("Status", style="bold")
        table.add_column("Rows / Notes", justify="right")
        table.add_column("Time (s)", justify="right")

        for node in summary.nodes:
            if node.resource_type == "test":
                continue
            color = "green" if node.status in {"SUCCESS", "PASS"} else "red"
            table.add_row(
                node.resource_type.title(),
                node.name,
                f"[{color}]{node.status}[/{color}]",
                self._node_note(node),
                str(node.execution_time),
            )

        passed, warned, failed = summary.test_counts
        table.add_row(
            "Tests",
            f"{sum(node.resource_type == 'test' for node in summary.nodes)} checks",
            f"[green]{passed} PASS[/green] / [yellow]{warned} WARN[/yellow] / [red]{failed} FAIL[/red]",
            "-",
            "-",
        )
        self.console.print(table)

    def _render_html(
        self,
        summary: AuditReport,
        success: bool,
        duration: float,
        as_of: str,
    ) -> str:
        # Escape dbt-generated names and results before embedding them in HTML.
        banner_color = "#16a34a" if success else "#dc2626"
        status_text = "SUCCEEDED" if success else "FAILED"

        resource_rows = "".join(
            f"<tr><td style='padding:10px;border-bottom:1px solid #e5e7eb;'>{escape(node.resource_type.title())}</td>"
            f"<td style='padding:10px;border-bottom:1px solid #e5e7eb;'>{escape(node.name)}</td>"
            f"<td style='padding:10px;border-bottom:1px solid #e5e7eb;'><b>{escape(node.status)}</b></td>"
            f"<td style='padding:10px;border-bottom:1px solid #e5e7eb;'>"
            f"{escape(self._node_note(node))}</td>"
            f"<td style='padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;'>{node.execution_time}s</td></tr>"
            for node in summary.nodes
            if node.resource_type != "test"
        )

        test_rows = "".join(
            f"<tr><td style='width:76px;padding:10px 8px;border-bottom:1px solid #e5e7eb;'>"
            f"<span style='display:inline-block;padding:4px 8px;border-radius:999px;background:{self._test_status_colors(test.status)[0]};"
            f"color:{self._test_status_colors(test.status)[1]};font-weight:bold;font-size:12px;'>{escape(test.status)}</span></td>"
            f"<td style='padding:10px 8px;border-bottom:1px solid #e5e7eb;font-size:13px;overflow-wrap:anywhere;word-break:break-word;'>{escape(test.name)}</td>"
            f"<td style='width:110px;padding:10px 8px;border-bottom:1px solid #e5e7eb;text-align:right;font-size:12px;color:#475569;'>"
            f"{self._test_result_detail(test)}</td></tr>"
            for test in summary.nodes
            if test.resource_type == "test"
        )
        test_count = sum(node.resource_type == "test" for node in summary.nodes)
        passed, warned, failed = summary.test_counts
        other = test_count - passed - warned - failed
        test_summary = "".join(
            f"<td style='width:25%;padding:10px;text-align:center;border:1px solid #e2e8f0;'>"
            f"<div style='font-size:20px;font-weight:bold;color:{color};'>{count}</div>"
            f"<div style='font-size:11px;color:#475569;text-transform:uppercase;'>{label}</div></td>"
            for count, label, color in (
                (passed, "Passed", "#15803d"),
                (warned, "Warnings", "#b45309"),
                (failed, "Failed", "#b91c1c"),
                (other, "Other", "#475569"),
            )
        )

        return f"""
        <html>
        <body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f8fafc;padding:24px;color:#1e293b;">
          <div style="max-width:680px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 12px rgba(0,0,0,0.06);">
            <div style="background:{banner_color};color:#ffffff;padding:20px 24px;">
              <h2 style="margin:0;font-size:20px;">taxiflow Pipeline {status_text}</h2>
              <p style="margin:6px 0 0;font-size:13px;opacity:0.9;">Invocation ID: {escape(summary.invocation_id)} • Duration: {duration}s • As-of: {escape(as_of)}</p>
            </div>
            <div style="padding:24px;">
              <h3 style="margin:0 0 12px;font-size:16px;">dbt Resources Execution Summary</h3>
              <table style="width:100%;border-collapse:collapse;margin-bottom:24px;font-size:14px;">
                <thead>
                  <tr style="background:#f8fafc;text-align:left;color:#475569;">
                    <th style="padding:10px;border-bottom:2px solid #e2e8f0;">Type</th>
                    <th style="padding:10px;border-bottom:2px solid #e2e8f0;">Name</th>
                    <th style="padding:10px;border-bottom:2px solid #e2e8f0;">Status</th>
                    <th style="padding:10px;border-bottom:2px solid #e2e8f0;">Rows / Impact</th>
                    <th style="padding:10px;border-bottom:2px solid #e2e8f0;text-align:right;">Time</th>
                  </tr>
                </thead>
                <tbody>{resource_rows}</tbody>
              </table>
              <h3 style="margin:0 0 12px;font-size:16px;">Data Quality Tests <span style="font-size:13px;font-weight:normal;color:#64748b;">({test_count} checks)</span></h3>
              <table role="presentation" style="width:100%;table-layout:fixed;border-collapse:collapse;margin-bottom:16px;"><tbody><tr>{test_summary}</tr></tbody></table>
              <table style="width:100%;table-layout:fixed;border-collapse:collapse;">
                <thead><tr style="background:#f8fafc;text-align:left;color:#475569;font-size:12px;">
                  <th style="width:76px;padding:8px;">Status</th>
                  <th style="padding:8px;">Test</th>
                  <th style="width:110px;padding:8px;text-align:right;">Result</th>
                </tr></thead>
                <tbody>{test_rows}</tbody>
              </table>
            </div>
          </div>
        </body>
        </html>
        """

    @staticmethod
    def _test_status_colors(status: str) -> tuple[str, str]:
        if status == "PASS":
            return "#dcfce7", "#166534"
        if status == "WARN":
            return "#fef3c7", "#92400e"
        if status in {"FAIL", "ERROR"}:
            return "#fee2e2", "#991b1b"
        return "#e2e8f0", "#334155"

    @staticmethod
    def _test_result_detail(test: NodeResult) -> str:
        if test.failures is None:
            return "Failure count unavailable"
        label = "failing row" if test.failures == 1 else "failing rows"
        return f"{test.failures:,} {label}"

    @staticmethod
    def _node_note(node: NodeResult) -> str:
        if node.materialized == "incremental":
            new_rows = (
                node.incremental_rows
                if node.incremental_rows is not None
                else node.rows_affected
            )
            total = (
                f" (Total: {node.total_rows:,})"
                if node.total_rows is not None
                else " (Total unavailable)"
            )
            return f"Incremental: +{new_rows:,} new{total}"

        kind = (node.materialized or node.resource_type).title()
        if node.rows_affected > 0:
            return f"{kind}: Built ({node.rows_affected:,} rows)"
        return f"{kind}: Built"

    def send_email_report(
        self,
        summary: AuditReport,
        success: bool,
        duration: float,
        as_of: str,
    ) -> None:
        """Send the HTML pipeline report through the configured SMTP server."""
        settings = self.settings
        sender = settings.sender
        status_label = "SUCCESS" if success else "FAILED"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[{status_label}] taxiflow Summary ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
        msg["From"] = sender
        msg["To"] = settings.recipient
        msg.attach(MIMEText(self._render_html(summary, success, duration, as_of), "html"))

        with smtplib.SMTP(settings.host, settings.port) as server:
            if not settings.is_local:
                server.starttls()
                if settings.user and settings.password:
                    server.login(settings.user, settings.password)
            server.sendmail(sender, settings.recipient, msg.as_string())

        self.console.print(
            f"[bold green]Email sent via {settings.host}:{settings.port} to {settings.recipient}[/bold green]"
        )
