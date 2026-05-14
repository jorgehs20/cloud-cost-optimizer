"""EC2 right-sizing analyzer based on CloudWatch CPU/memory utilization."""

from dataclasses import dataclass
from typing import Any

import boto3

from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Recommendation, Risk

# Approximate monthly cost for common instance types (on-demand, us-east-1)
INSTANCE_COSTS = {
    "t3.micro": 7.59,
    "t3.small": 15.18,
    "t3.medium": 30.37,
    "t3.large": 60.74,
    "t3.xlarge": 121.47,
    "m5.large": 69.12,
    "m5.xlarge": 138.24,
    "m5.2xlarge": 276.48,
    "m5.4xlarge": 552.96,
    "c5.large": 61.20,
    "c5.xlarge": 122.40,
    "r5.large": 90.72,
    "r5.xlarge": 181.44,
}

# Downsize mapping — what to recommend as the smaller variant
DOWNSIZE_MAP = {
    "m5.4xlarge": "m5.2xlarge",
    "m5.2xlarge": "m5.xlarge",
    "m5.xlarge": "m5.large",
    "t3.xlarge": "t3.large",
    "t3.large": "t3.medium",
    "t3.medium": "t3.small",
    "c5.xlarge": "c5.large",
    "r5.xlarge": "r5.large",
}


class EC2Analyzer:
    """Analyze EC2 instances for right-sizing opportunities."""

    def __init__(
        self,
        session: boto3.Session,
        collector: CloudWatchCollector,
        threshold: float = 10.0,
    ):
        self.ec2 = session.client("ec2")
        self.collector = collector
        self.threshold = threshold

    def analyze(self) -> list[Recommendation]:
        """Scan running EC2 instances and recommend downsizing for underutilized ones."""
        recommendations: list[Recommendation] = []
        instances = self._get_running_instances()

        for instance in instances:
            instance_id = instance["InstanceId"]
            instance_type = instance["InstanceType"]

            avg_cpu = self.collector.get_average_cpu(instance_id)

            if avg_cpu is not None and avg_cpu < self.threshold:
                savings = self._calculate_savings(instance_type)
                if savings > 0:
                    risk = Risk.LOW if avg_cpu < 5 else Risk.MEDIUM
                    recommendations.append(
                        Recommendation(
                            resource_id=instance_id,
                            resource_type="EC2",
                            description=f"Oversized (avg {avg_cpu:.0f}% CPU)",
                            savings_monthly=savings,
                            effort=Effort.LOW,
                            risk=risk,
                            current_config=instance_type,
                            recommended_config=DOWNSIZE_MAP.get(instance_type, "review"),
                        )
                    )

        return recommendations

    def _get_running_instances(self) -> list[dict[str, Any]]:
        """Get all running EC2 instances."""
        paginator = self.ec2.get_paginator("describe_instances")
        instances = []

        for page in paginator.paginate(
            Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
        ):
            for reservation in page["Reservations"]:
                instances.extend(reservation["Instances"])

        return instances

    def _calculate_savings(self, instance_type: str) -> float:
        """Estimate monthly savings from downsizing."""
        current_cost = INSTANCE_COSTS.get(instance_type, 0)
        target_type = DOWNSIZE_MAP.get(instance_type)

        if not target_type:
            return 0.0

        target_cost = INSTANCE_COSTS.get(target_type, current_cost * 0.5)
        return current_cost - target_cost
