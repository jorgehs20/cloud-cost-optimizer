"""Cost and Usage Report (CUR) collector — parse AWS CUR data for cost insights."""

import csv
import gzip
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import boto3


@dataclass
class CostLineItem:
    """Represents a single CUR line item."""

    timestamp: datetime
    service: str
    resource_id: str
    usage_type: str
    cost: float
    region: str
    account_id: str
    tags: dict[str, str] = field(default_factory=dict)


class CURCollector:
    """Parse AWS Cost and Usage Reports from S3 or local files."""

    def __init__(self, session: boto3.Session, bucket: Optional[str] = None, prefix: str = ""):
        self.s3 = session.client("s3")
        self.bucket = bucket
        self.prefix = prefix
        self._line_items: list[CostLineItem] = []

    def load_from_s3(self, month: str = "") -> list[CostLineItem]:
        """Download and parse CUR files from S3.

        Args:
            month: Target month in YYYY-MM format. Defaults to current month.
        """
        if not self.bucket:
            raise ValueError("S3 bucket not configured for CUR collection")

        if not month:
            month = datetime.utcnow().strftime("%Y-%m")

        # List CUR manifest files
        prefix = f"{self.prefix}/{month}" if self.prefix else month
        response = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)

        for obj in response.get("Contents", []):
            key = obj["Key"]
            if key.endswith(".csv.gz"):
                self._parse_s3_file(key)

        return self._line_items

    def load_from_local(self, file_path: str) -> list[CostLineItem]:
        """Parse a local CUR CSV file (plain or gzipped)."""
        path = Path(file_path)

        if path.suffix == ".gz":
            with gzip.open(path, "rt", encoding="utf-8") as f:
                self._parse_csv(f)
        else:
            with open(path, "r", encoding="utf-8") as f:
                self._parse_csv(f)

        return self._line_items

    def get_cost_by_service(self) -> dict[str, float]:
        """Aggregate costs by service."""
        costs: dict[str, float] = {}
        for item in self._line_items:
            costs[item.service] = costs.get(item.service, 0.0) + item.cost
        return dict(sorted(costs.items(), key=lambda x: x[1], reverse=True))

    def get_cost_by_resource(self, top_n: int = 20) -> list[tuple[str, float]]:
        """Get top N resources by cost."""
        costs: dict[str, float] = {}
        for item in self._line_items:
            if item.resource_id:
                costs[item.resource_id] = costs.get(item.resource_id, 0.0) + item.cost
        sorted_items = sorted(costs.items(), key=lambda x: x[1], reverse=True)
        return sorted_items[:top_n]

    def _parse_s3_file(self, key: str) -> None:
        """Download and parse a single CUR file from S3."""
        local_path = f"/tmp/cur_{os.path.basename(key)}"
        self.s3.download_file(self.bucket, key, local_path)

        try:
            self.load_from_local(local_path)
        finally:
            os.unlink(local_path)

    def _parse_csv(self, file_obj) -> None:
        """Parse CUR CSV content."""
        reader = csv.DictReader(file_obj)

        for row in reader:
            try:
                item = CostLineItem(
                    timestamp=datetime.strptime(
                        row.get("lineItem/UsageStartDate", ""), "%Y-%m-%dT%H:%M:%SZ"
                    ),
                    service=row.get("lineItem/ProductCode", "Unknown"),
                    resource_id=row.get("lineItem/ResourceId", ""),
                    usage_type=row.get("lineItem/UsageType", ""),
                    cost=float(row.get("lineItem/UnblendedCost", 0)),
                    region=row.get("product/region", ""),
                    account_id=row.get("lineItem/UsageAccountId", ""),
                )
                self._line_items.append(item)
            except (ValueError, KeyError):
                continue  # Skip malformed rows
