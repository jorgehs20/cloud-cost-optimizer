"""Data models for cost optimization recommendations."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Effort(Enum):
    """Implementation effort level."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Risk(Enum):
    """Risk level of implementing the recommendation."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Category(Enum):
    """Recommendation category."""

    RIGHT_SIZING = "Right-Sizing"
    IDLE_RESOURCE = "Idle Resource"
    STORAGE_OPTIMIZATION = "Storage Optimization"
    PURCHASE_OPTION = "Purchase Option"
    ARCHITECTURE = "Architecture"


@dataclass
class Recommendation:
    """A single cost optimization recommendation.

    Attributes:
        resource_id: AWS resource identifier (e.g., instance ID, volume ID)
        resource_type: Service type (EC2, RDS, S3, EBS)
        description: Human-readable description of the issue
        savings_monthly: Estimated monthly savings in USD
        effort: Implementation effort level
        risk: Risk level of applying this change
        current_config: Current resource configuration
        recommended_config: Recommended configuration
        category: Recommendation category
        tags: Additional metadata tags
    """

    resource_id: str
    resource_type: str
    description: str
    savings_monthly: float
    effort: Effort
    risk: Risk
    current_config: str = ""
    recommended_config: str = ""
    category: Category = Category.RIGHT_SIZING
    tags: dict[str, str] = field(default_factory=dict)

    @property
    def savings_annual(self) -> float:
        """Calculate annual savings."""
        return self.savings_monthly * 12

    @property
    def priority_score(self) -> float:
        """Calculate a priority score (higher = more impactful and easier).

        Score factors in savings, effort (inverse), and risk (inverse).
        """
        effort_weights = {Effort.LOW: 3.0, Effort.MEDIUM: 2.0, Effort.HIGH: 1.0}
        risk_weights = {Risk.LOW: 3.0, Risk.MEDIUM: 2.0, Risk.HIGH: 1.0}

        return (
            self.savings_monthly
            * effort_weights.get(self.effort, 1.0)
            * risk_weights.get(self.risk, 1.0)
        )

    def to_dict(self) -> dict:
        """Serialize recommendation to dictionary."""
        return {
            "resource_id": self.resource_id,
            "resource_type": self.resource_type,
            "description": self.description,
            "savings_monthly": self.savings_monthly,
            "savings_annual": self.savings_annual,
            "effort": self.effort.value,
            "risk": self.risk.value,
            "current_config": self.current_config,
            "recommended_config": self.recommended_config,
            "category": self.category.value,
            "priority_score": self.priority_score,
            "tags": self.tags,
        }
