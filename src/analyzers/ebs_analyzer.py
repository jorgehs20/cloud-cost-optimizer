"""EBS analyzer — detect unattached volumes and gp2→gp3 migration candidates."""

from typing import Any

import boto3

from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Recommendation, Risk

# gp2 vs gp3 pricing per GB-month (us-east-1)
GP2_PRICE_PER_GB = 0.10
GP3_PRICE_PER_GB = 0.08


class EBSAnalyzer:
    """Analyze EBS volumes for unattached volumes and gp2→gp3 migration."""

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
        """Scan EBS volumes for cost-saving opportunities."""
        recommendations: list[Recommendation] = []
        volumes = self._get_all_volumes()

        for vol in volumes:
            vol_id = vol["VolumeId"]
            vol_type = vol["VolumeType"]
            size_gb = vol["Size"]
            state = vol["State"]
            attachments = vol.get("Attachments", [])

            # Check for unattached volumes
            if state == "available" or not attachments:
                monthly_cost = self._estimate_volume_cost(vol_type, size_gb)
                recommendations.append(
                    Recommendation(
                        resource_id=vol_id,
                        resource_type="EBS",
                        description=f"Unattached volume ({size_gb} GB, {vol_type})",
                        savings_monthly=monthly_cost,
                        effort=Effort.LOW,
                        risk=Risk.LOW,
                        current_config=f"{vol_type}, {size_gb} GB",
                        recommended_config="Delete or snapshot and remove",
                    )
                )
                continue

            # Check for gp2 → gp3 migration
            if vol_type == "gp2":
                savings = size_gb * (GP2_PRICE_PER_GB - GP3_PRICE_PER_GB)
                recommendations.append(
                    Recommendation(
                        resource_id=vol_id,
                        resource_type="EBS",
                        description=f"gp2 → gp3 migration ({size_gb} GB)",
                        savings_monthly=savings,
                        effort=Effort.LOW,
                        risk=Risk.LOW,
                        current_config=f"gp2, {size_gb} GB",
                        recommended_config=f"gp3, {size_gb} GB (20% cheaper)",
                    )
                )

        return recommendations

    def _get_all_volumes(self) -> list[dict[str, Any]]:
        """Retrieve all EBS volumes."""
        paginator = self.ec2.get_paginator("describe_volumes")
        volumes = []

        for page in paginator.paginate():
            volumes.extend(page["Volumes"])

        return volumes

    def _estimate_volume_cost(self, vol_type: str, size_gb: int) -> float:
        """Estimate monthly cost for a volume."""
        price_map = {
            "gp2": 0.10,
            "gp3": 0.08,
            "io1": 0.125,
            "io2": 0.125,
            "st1": 0.045,
            "sc1": 0.015,
            "standard": 0.05,
        }
        price_per_gb = price_map.get(vol_type, 0.10)
        return size_gb * price_per_gb
