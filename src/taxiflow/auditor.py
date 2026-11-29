"""Audit dbt execution results and enrich them with model row counts."""

from dataclasses import replace
import json
from typing import Any

import duckdb

from taxiflow.dto.audit.audit_report import AuditReport
from taxiflow.dto.audit.node_result import NodeResult
from taxiflow.dto.path_config import PathConfig


class Auditor:
    """Build an audit report from dbt run results and manifest metadata."""

    def collect_audit_report(self, paths: PathConfig) -> AuditReport:
        """Collect dbt node outcomes and row counts for configured paths."""
        if not paths.run_results_path.exists():
            raise FileNotFoundError(f"{paths.run_results_path} not found")
        if not paths.dbt_manifest_path.exists():
            raise FileNotFoundError(f"{paths.dbt_manifest_path} not found")

        data = json.loads(paths.run_results_path.read_text())
        manifest = json.loads(paths.dbt_manifest_path.read_text())
        manifest_nodes = manifest.get("nodes", {})
        adapter_type = manifest.get("metadata", {}).get("adapter_type")
        report = AuditReport(
            invocation_id=data.get("metadata", {}).get("invocation_id", "unknown")
        )
        # DuckDB row counts require a live connection and are collected in one pass.
        duckdb_models: list[tuple[int, dict[str, Any]]] = []

        for result in data.get("results", []):
            unique_id = result.get("unique_id", "")
            if not unique_id:
                raise ValueError("dbt run result is missing unique_id")

            manifest_node = manifest_nodes.get(unique_id, {})
            resource_type = manifest_node.get("resource_type") or unique_id.split(".", 1)[0]
            config = manifest_node.get("config") or {}
            materialized = config.get("materialized")
            if not materialized and resource_type == "model":
                raise ValueError(f"Materialization metadata for {unique_id} is missing from manifest")

            adapter_response = result.get("adapter_response") or {}
            rows_affected = adapter_response.get("rows_affected", 0) or 0
            node = NodeResult(
                name=(
                    self._test_display_name(manifest_node, manifest_nodes)
                    if resource_type == "test"
                    else manifest_node.get("name", unique_id.rsplit(".", 1)[-1])
                ),
                resource_type=resource_type,
                status=result.get("status", "unknown").upper(),
                execution_time=round(result.get("execution_time", 0.0), 2),
                rows_affected=int(rows_affected),
                materialized=materialized or resource_type,
                failures=(
                    int(result["failures"])
                    if result.get("failures") is not None
                    else None
                ),
            )
            report.nodes.append(node)
            if (
                adapter_type == "duckdb"
                and resource_type == "model"
                and materialized != "ephemeral"
                and node.status == "SUCCESS"
            ):
                duckdb_models.append((len(report.nodes) - 1, manifest_node))

        if duckdb_models:
            con = duckdb.connect(str(paths.duckdb_path), read_only=True)
            try:
                for node_index, manifest_node in duckdb_models:
                    node = report.nodes[node_index]
                    relation = self._model_relation(manifest_node)
                    row_count = con.execute(
                        f"SELECT COUNT(*) FROM {relation}"
                    ).fetchone()
                    if row_count is None:
                        raise RuntimeError(f"Could not count rows in model {relation}")
                    rows_affected = int(row_count[0])

                    if node.materialized == "incremental":
                        # Prefer the invocation marker when the model tracks dbt runs.
                        columns = {
                            row[0].casefold()
                            for row in con.execute(
                                f"DESCRIBE SELECT * FROM {relation}"
                            ).fetchall()
                        }
                        if "dbt_invocation_id" in columns and report.invocation_id != "unknown":
                            incremental = con.execute(
                                f"SELECT COUNT(*) FROM {relation} "
                                'WHERE "dbt_invocation_id" = ?',
                                [report.invocation_id],
                            ).fetchone()
                            incremental_rows = int(incremental[0]) if incremental else 0
                        else:
                            incremental_rows = node.rows_affected

                        report.nodes[node_index] = replace(
                            node,
                            incremental_rows=incremental_rows,
                            total_rows=rows_affected,
                        )
                    else:
                        report.nodes[node_index] = replace(
                            node,
                            rows_affected=rows_affected,
                        )
            finally:
                con.close()

        return report

    @staticmethod
    def _test_display_name(
        manifest_node: dict[str, Any],
        manifest_nodes: dict[str, Any],
    ) -> str:
        metadata = manifest_node.get("test_metadata") or {}
        test_type = metadata.get("name")
        if not isinstance(test_type, str):
            return manifest_node.get("name", "Unknown test").replace("_", " ").title()

        labels = {
            "accepted_values": "Accepted values",
            "not_null": "Not null",
            "unique": "Unique",
            "relationships": "Valid relationship",
            "at_least_one": "At least one row",
            "equal_rowcount": "Equal row counts",
            "unique_combination_of_columns": "Unique column combination",
        }
        label = labels.get(test_type, test_type.replace("_", " ").title())
        dependencies = manifest_node.get("depends_on", {}).get("nodes", [])
        models = [
            manifest_nodes[unique_id].get("name", unique_id.rsplit(".", 1)[-1])
            for unique_id in dependencies
            if unique_id in manifest_nodes
            and manifest_nodes[unique_id].get("resource_type") in {"model", "seed", "snapshot"}
        ]
        kwargs = metadata.get("kwargs") or {}

        if test_type == "equal_rowcount":
            detail = " vs ".join(models)
        else:
            target = models[0] if models else ""
            column = kwargs.get("column_name")
            columns = kwargs.get("combination_of_columns")
            if isinstance(columns, list):
                column = ", ".join(str(item) for item in columns)
            detail = ".".join(part for part in (target, column) if part)

        return f"{label}: {detail}" if detail else label

    @staticmethod
    def _model_relation(manifest_node: dict[str, Any]) -> str:
        identifiers = (
            manifest_node.get("database"),
            manifest_node.get("schema"),
            manifest_node.get("alias") or manifest_node.get("name"),
        )
        quoted_identifiers = []
        for identifier in identifiers:
            if not isinstance(identifier, str) or not identifier:
                raise ValueError(
                    "Model is missing relation metadata in dbt manifest"
                )
            quoted_identifiers.append(Auditor._quote_identifier(identifier))
        return ".".join(quoted_identifiers)

    @staticmethod
    def _quote_identifier(identifier: str) -> str:
        return '"' + identifier.replace('"', '""') + '"'
