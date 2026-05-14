# Adding Custom Analyzers

This guide explains how to create your own service analyzer for the Cloud Cost Optimizer.

## Architecture Overview

Each analyzer follows a simple pattern:

```
┌─────────────┐     ┌────────────────────┐     ┌──────────────────┐
│ boto3 APIs  │────▶│  YourAnalyzer      │────▶│  Recommendation  │
│ CloudWatch  │     │  .analyze()        │     │  (dataclass)     │
└─────────────┘     └────────────────────┘     └──────────────────┘
```

## Step-by-Step

### 1. Create the Analyzer File

Create `src/analyzers/your_service_analyzer.py`:

```python
"""Your service analyzer — describe what it detects."""

from typing import Any

import boto3

from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Recommendation, Risk


class YourServiceAnalyzer:
    """Analyze <service> for cost optimization opportunities."""

    def __init__(
        self,
        session: boto3.Session,
        collector: CloudWatchCollector,
        threshold: float = 10.0,
    ):
        self.client = session.client("your-service")
        self.collector = collector
        self.threshold = threshold

    def analyze(self) -> list[Recommendation]:
        """Main analysis entry point. Returns a list of recommendations."""
        recommendations: list[Recommendation] = []
        resources = self._get_resources()

        for resource in resources:
            # Your analysis logic here
            if self._is_wasteful(resource):
                recommendations.append(
                    Recommendation(
                        resource_id=resource["Id"],
                        resource_type="YourService",
                        description="What's wrong",
                        savings_monthly=self._calculate_savings(resource),
                        effort=Effort.LOW,
                        risk=Risk.LOW,
                        current_config="current state",
                        recommended_config="better state",
                    )
                )

        return recommendations

    def _get_resources(self) -> list[dict[str, Any]]:
        """Fetch resources from AWS."""
        # Use paginators for large result sets
        paginator = self.client.get_paginator("list_resources")
        resources = []
        for page in paginator.paginate():
            resources.extend(page["Resources"])
        return resources

    def _is_wasteful(self, resource: dict) -> bool:
        """Determine if a resource is wasting money."""
        # Implement your detection logic
        return False

    def _calculate_savings(self, resource: dict) -> float:
        """Estimate monthly savings."""
        return 0.0
```

### 2. Register the Analyzer

Update `src/analyzers/__init__.py`:

```python
from src.analyzers.your_service_analyzer import YourServiceAnalyzer

__all__ = [..., "YourServiceAnalyzer"]
```

Update the `ANALYZER_MAP` in `src/cli.py`:

```python
from src.analyzers.your_service_analyzer import YourServiceAnalyzer

ANALYZER_MAP = {
    ...
    "your-service": YourServiceAnalyzer,
}
```

### 3. Write Tests

Create `tests/test_your_service_analyzer.py`:

```python
from unittest.mock import MagicMock
import pytest
from src.analyzers.your_service_analyzer import YourServiceAnalyzer


@pytest.fixture
def analyzer():
    session = MagicMock()
    collector = MagicMock()
    return YourServiceAnalyzer(session=session, collector=collector)


def test_detects_waste(analyzer):
    # Mock AWS responses
    # Assert recommendations are generated
    pass
```

### 4. Add Required IAM Permissions

Document what permissions your analyzer needs in the README:

```
- yourservice:Describe*
- yourservice:List*
```

## Guidelines

- **Keep analyzers focused** — one service per analyzer
- **Use paginators** — never assume a single API page is complete
- **Handle exceptions** — AWS APIs can fail; don't crash the whole scan
- **Be conservative with savings estimates** — underestimate rather than overestimate
- **Set appropriate risk levels:**
  - `LOW` — no downtime, easily reversible
  - `MEDIUM` — may require maintenance window or has some complexity
  - `HIGH` — potential for service disruption if done wrong

## Example Analyzer Ideas

| Service | Detection | Savings |
|---------|-----------|---------|
| Lambda | Over-provisioned memory | ~30% per function |
| ElastiCache | Underutilized clusters | $50-500/mo |
| NAT Gateway | Cross-AZ traffic | Variable |
| CloudFront | Unused distributions | $1-100/mo |
| ECS/Fargate | Over-provisioned tasks | ~40% per task |
| DynamoDB | Over-provisioned capacity | Variable |
