"""Data transfer object for an individual dbt audit result."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NodeResult:
    """Execution details for one dbt model, seed, snapshot, or test."""

    name: str
    resource_type: str
    status: str
    execution_time: float
    rows_affected: int = 0
    materialized: str | None = None
    incremental_rows: int | None = None
    total_rows: int | None = None
    failures: int | None = None
