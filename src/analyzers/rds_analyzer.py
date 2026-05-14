"""RDS analyzer — detect idle databases and oversized instances."""

from typing import Any

import boto3

from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Recommendation, Risk

# Approximate monthly costs for common RDS instance classes
RDS_COSTS = {
    "db.t3.micro": 12.41,
    "db.t3.small": 24.82,
    "db.t3.medium": 49.64,
    "db.t3.large": 99.28,
    "db.m5.large": 124.10,
    "db.m5.xlarge": 248.20,
    "db.m5.2xlarge": 496.40,
    "db.r5.large": 172.80,
    "db.r5.xlarge": 345.60,
    "db.r5.2xlarge": 691.20,
}

IDLE_CONNECTIONS_THRESHOLD = 1  # avg connections over the lookback period
LOW_CPU_THRESHOLD = 5.0


class RDSAnalyzer:
    """Analyze RDS instances for idle or oversized databases."""

    def __init__(
        self,
        session: boto3.Session,
        collector: CloudWatchCollector,
        threshold: float = 10.0,
    ):
        self.rds = session.client("rds")
        self.collector = collector
        self.threshold = threshold

    def analyze(self) -> list[Recommendation]:
        """Scan RDS instances for cost-saving opportunities."""
        recommendations: list[Recommendation] = []
        instances = self._get_db_instances()

        for db in instances:
            db_id = db["DBInstanceIdentifier"]
            db_class = db["DBInstanceClass"]

            # Check for idle databases (near-zero connections)
            avg_connections = self.collector.get_rds_connections(db_id)
            if avg_connections is not None and avg_connections < IDLE_CONNECTIONS_THRESHOLD:
                monthly_cost = RDS_COSTS.get(db_class, 150.0)
                recommendations.append(
                    Recommendation(
                        resource_id=db_id,
                        resource_type="RDS",
                        description=f"Idle ({avg_connections:.0f} conns avg over lookback)",
                        savings_monthly=monthly_cost * 0.9,  # assume 90% savings if stopped
                        effort=Effort.MEDIUM,
                        risk=Risk.MEDIUM,
                        current_config=db_class,
                        recommended_config="Stop or delete",
                    )
                )
                continue

            # Check for oversized instances (low CPU)
            avg_cpu = self.collector.get_rds_cpu(db_id)
            if avg_cpu is not None and avg_cpu < LOW_CPU_THRESHOLD:
                current_cost = RDS_COSTS.get(db_class, 150.0)
                savings = current_cost * 0.4  # ~40% savings from downsizing
                recommendations.append(
                    Recommendation(
                        resource_id=db_id,
                        resource_type="RDS",
                        description=f"Oversized (avg {avg_cpu:.1f}% CPU)",
                        savings_monthly=savings,
                        effort=Effort.MEDIUM,
                        risk=Risk.MEDIUM,
                        current_config=db_class,
                        recommended_config="Downsize one tier",
                    )
                )

        return recommendations

    def _get_db_instances(self) -> list[dict[str, Any]]:
        """Retrieve all RDS instances."""
        paginator = self.rds.get_paginator("describe_db_instances")
        instances = []

        for page in paginator.paginate():
            instances.extend(page["DBInstances"])

        return instances
