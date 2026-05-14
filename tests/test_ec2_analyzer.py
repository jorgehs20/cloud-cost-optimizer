"""Unit tests for EC2 analyzer with mocked boto3."""

from unittest.mock import MagicMock, patch

import pytest

from src.analyzers.ec2_analyzer import EC2Analyzer
from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Effort, Risk


@pytest.fixture
def mock_session():
    """Create a mock boto3 session."""
    session = MagicMock()
    return session


@pytest.fixture
def mock_collector():
    """Create a mock CloudWatch collector."""
    collector = MagicMock(spec=CloudWatchCollector)
    return collector


@pytest.fixture
def analyzer(mock_session, mock_collector):
    """Create an EC2Analyzer with mocked dependencies."""
    mock_session.client.return_value = MagicMock()
    return EC2Analyzer(session=mock_session, collector=mock_collector, threshold=10.0)


class TestEC2Analyzer:
    """Tests for EC2 right-sizing recommendations."""

    def test_identifies_underutilized_instance(self, analyzer, mock_collector):
        """Underutilized m5.xlarge should recommend downsizing."""
        # Mock EC2 paginator response
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-abc123",
                                "InstanceType": "m5.xlarge",
                                "State": {"Name": "running"},
                            }
                        ]
                    }
                ]
            }
        ]
        analyzer.ec2.get_paginator.return_value = mock_paginator

        # Mock low CPU utilization
        mock_collector.get_average_cpu.return_value = 4.0

        recommendations = analyzer.analyze()

        assert len(recommendations) == 1
        rec = recommendations[0]
        assert rec.resource_id == "i-abc123"
        assert rec.resource_type == "EC2"
        assert rec.effort == Effort.LOW
        assert rec.savings_monthly > 0
        assert "Oversized" in rec.description

    def test_skips_well_utilized_instance(self, analyzer, mock_collector):
        """Instance with >10% CPU should not be flagged."""
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-healthy123",
                                "InstanceType": "m5.large",
                                "State": {"Name": "running"},
                            }
                        ]
                    }
                ]
            }
        ]
        analyzer.ec2.get_paginator.return_value = mock_paginator
        mock_collector.get_average_cpu.return_value = 45.0

        recommendations = analyzer.analyze()

        assert len(recommendations) == 0

    def test_handles_no_metrics(self, analyzer, mock_collector):
        """Instance with no CloudWatch data should be skipped."""
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-nometrics",
                                "InstanceType": "t3.large",
                                "State": {"Name": "running"},
                            }
                        ]
                    }
                ]
            }
        ]
        analyzer.ec2.get_paginator.return_value = mock_paginator
        mock_collector.get_average_cpu.return_value = None

        recommendations = analyzer.analyze()

        assert len(recommendations) == 0

    def test_risk_levels_by_cpu(self, analyzer, mock_collector):
        """Very low CPU (<5%) should be low risk; 5-10% medium risk."""
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {"InstanceId": "i-verylow", "InstanceType": "m5.xlarge"},
                            {"InstanceId": "i-medlow", "InstanceType": "m5.xlarge"},
                        ]
                    }
                ]
            }
        ]
        analyzer.ec2.get_paginator.return_value = mock_paginator
        mock_collector.get_average_cpu.side_effect = [2.0, 8.0]

        recommendations = analyzer.analyze()

        assert len(recommendations) == 2
        assert recommendations[0].risk == Risk.LOW
        assert recommendations[1].risk == Risk.MEDIUM

    def test_unknown_instance_type_no_recommendation(self, analyzer, mock_collector):
        """Instance type not in downsize map should return 0 savings."""
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {"InstanceId": "i-exotic", "InstanceType": "x2idn.32xlarge"},
                        ]
                    }
                ]
            }
        ]
        analyzer.ec2.get_paginator.return_value = mock_paginator
        mock_collector.get_average_cpu.return_value = 3.0

        recommendations = analyzer.analyze()

        # No downsize mapping → no recommendation
        assert len(recommendations) == 0
