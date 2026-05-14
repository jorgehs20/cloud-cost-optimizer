"""S3 analyzer — detect missing lifecycle policies and intelligent tiering opportunities."""

from typing import Any

import boto3
from botocore.exceptions import ClientError

from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Recommendation, Risk

# Estimated savings from enabling lifecycle/intelligent tiering per GB
LIFECYCLE_SAVINGS_PER_GB = 0.008  # rough monthly savings per GB with proper lifecycle


class S3Analyzer:
    """Analyze S3 buckets for lifecycle and storage class optimization."""

    def __init__(
        self,
        session: boto3.Session,
        collector: CloudWatchCollector,
        threshold: float = 10.0,
    ):
        self.s3 = session.client("s3")
        self.cloudwatch = session.client("cloudwatch")
        self.threshold = threshold

    def analyze(self) -> list[Recommendation]:
        """Scan S3 buckets for cost optimization opportunities."""
        recommendations: list[Recommendation] = []
        buckets = self._list_buckets()

        for bucket_name in buckets:
            # Check lifecycle policy
            has_lifecycle = self._has_lifecycle_policy(bucket_name)
            if not has_lifecycle:
                size_gb = self._get_bucket_size_gb(bucket_name)
                if size_gb > 1.0:  # only recommend for buckets > 1 GB
                    estimated_savings = size_gb * LIFECYCLE_SAVINGS_PER_GB
                    recommendations.append(
                        Recommendation(
                            resource_id=f"s3://{bucket_name}",
                            resource_type="S3",
                            description="No lifecycle policy configured",
                            savings_monthly=estimated_savings,
                            effort=Effort.LOW,
                            risk=Risk.LOW,
                            current_config="Standard, no lifecycle",
                            recommended_config="Add transition + expiration rules",
                        )
                    )

            # Check for intelligent tiering opportunity
            if not self._uses_intelligent_tiering(bucket_name):
                size_gb = self._get_bucket_size_gb(bucket_name)
                if size_gb > 50.0:  # only for large buckets
                    savings = size_gb * 0.004
                    recommendations.append(
                        Recommendation(
                            resource_id=f"s3://{bucket_name}",
                            resource_type="S3",
                            description="Not using Intelligent-Tiering",
                            savings_monthly=savings,
                            effort=Effort.LOW,
                            risk=Risk.LOW,
                            current_config="Standard storage",
                            recommended_config="Enable S3 Intelligent-Tiering",
                        )
                    )

        return recommendations

    def _list_buckets(self) -> list[str]:
        """List all S3 bucket names."""
        response = self.s3.list_buckets()
        return [b["Name"] for b in response.get("Buckets", [])]

    def _has_lifecycle_policy(self, bucket_name: str) -> bool:
        """Check if a bucket has a lifecycle configuration."""
        try:
            self.s3.get_bucket_lifecycle_configuration(Bucket=bucket_name)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchLifecycleConfiguration":
                return False
            raise

    def _get_bucket_size_gb(self, bucket_name: str) -> float:
        """Get approximate bucket size from CloudWatch BucketSizeBytes metric."""
        try:
            from datetime import datetime, timedelta

            response = self.cloudwatch.get_metric_statistics(
                Namespace="AWS/S3",
                MetricName="BucketSizeBytes",
                Dimensions=[
                    {"Name": "BucketName", "Value": bucket_name},
                    {"Name": "StorageType", "Value": "StandardStorage"},
                ],
                StartTime=datetime.utcnow() - timedelta(days=2),
                EndTime=datetime.utcnow(),
                Period=86400,
                Statistics=["Average"],
            )
            datapoints = response.get("Datapoints", [])
            if datapoints:
                return datapoints[-1]["Average"] / (1024**3)
        except Exception:
            pass
        return 0.0

    def _uses_intelligent_tiering(self, bucket_name: str) -> bool:
        """Check if bucket objects use Intelligent-Tiering (sample check)."""
        try:
            response = self.s3.list_objects_v2(Bucket=bucket_name, MaxKeys=10)
            for obj in response.get("Contents", []):
                head = self.s3.head_object(Bucket=bucket_name, Key=obj["Key"])
                if head.get("StorageClass") == "INTELLIGENT_TIERING":
                    return True
        except Exception:
            pass
        return False
