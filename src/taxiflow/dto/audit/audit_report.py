"""Data transfer object for an aggregated dbt audit report."""

from dataclasses import dataclass, field
from taxiflow.dto.audit.node_result import NodeResult


@dataclass
class AuditReport:
    """Invocation metadata and audit results collected from dbt."""

    invocation_id: str
    nodes: list[NodeResult] = field(default_factory=list)

    @property
    def test_counts(self) -> tuple[int, int, int]:
        """Return counts for passed, warned, and failed dbt tests."""
        tests = (node for node in self.nodes if node.resource_type == "test")
        statuses = [test.status for test in tests]
        passed = statuses.count("PASS")
        warned = statuses.count("WARN")
        failed = statuses.count("FAIL")
        return passed, warned, failed
