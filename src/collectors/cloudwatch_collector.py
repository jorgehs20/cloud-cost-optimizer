"""CloudWatch metrics collector — gather utilization data for analysis."""

from datetime import datetime, timedelta
from typing import Optional

import boto3


class CloudWatchCollector:
    """Collect CloudWatch metrics for EC2, RDS, and other services."""

    def __init__(self, session: boto3.Session, lookback_days: int = 14):
        self.cloudwatch = session.client("cloudwatch")
        self.lookback_days = lookback_days
        self._start_time = datetime.utcnow() - timedelta(days=lookback_days)
        self._end_time = datetime.utcnow()

    def get_average_cpu(self, instance_id: str) -> Optional[float]:
        """Get average CPU utilization for an EC2 instance over the lookback period."""
        response = self.cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=self._start_time,
            EndTime=self._end_time,
            Period=3600,  # 1-hour intervals
            Statistics=["Average"],
        )

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return None

        return sum(dp["Average"] for dp in datapoints) / len(datapoints)

    def get_max_cpu(self, instance_id: str) -> Optional[float]:
        """Get maximum CPU utilization for an EC2 instance."""
        response = self.cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=self._start_time,
            EndTime=self._end_time,
            Period=3600,
            Statistics=["Maximum"],
        )

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return None

        return max(dp["Maximum"] for dp in datapoints)

    def get_rds_connections(self, db_identifier: str) -> Optional[float]:
        """Get average number of database connections for an RDS instance."""
        response = self.cloudwatch.get_metric_statistics(
            Namespace="AWS/RDS",
            MetricName="DatabaseConnections",
            Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_identifier}],
            StartTime=self._start_time,
            EndTime=self._end_time,
            Period=3600,
            Statistics=["Average"],
        )

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return None

        return sum(dp["Average"] for dp in datapoints) / len(datapoints)

    def get_rds_cpu(self, db_identifier: str) -> Optional[float]:
        """Get average CPU for an RDS instance."""
        response = self.cloudwatch.get_metric_statistics(
            Namespace="AWS/RDS",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_identifier}],
            StartTime=self._start_time,
            EndTime=self._end_time,
            Period=3600,
            Statistics=["Average"],
        )

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return None

        return sum(dp["Average"] for dp in datapoints) / len(datapoints)

    def get_network_in(self, instance_id: str) -> Optional[float]:
        """Get average NetworkIn bytes for an EC2 instance."""
        response = self.cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="NetworkIn",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=self._start_time,
            EndTime=self._end_time,
            Period=86400,
            Statistics=["Average"],
        )

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return None

        return sum(dp["Average"] for dp in datapoints) / len(datapoints)
