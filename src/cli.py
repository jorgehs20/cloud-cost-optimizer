"""CLI entry point for Cloud Cost Optimizer."""

import json
from datetime import datetime

import click
from rich.console import Console
from rich.table import Table

from src.analyzers.ec2_analyzer import EC2Analyzer
from src.analyzers.rds_analyzer import RDSAnalyzer
from src.analyzers.s3_analyzer import S3Analyzer
from src.analyzers.ebs_analyzer import EBSAnalyzer
from src.collectors.cloudwatch_collector import CloudWatchCollector
from src.models.recommendation import Recommendation
from src.reports.html_report import HTMLReportGenerator

console = Console()

ANALYZER_MAP = {
    "ec2": EC2Analyzer,
    "rds": RDSAnalyzer,
    "s3": S3Analyzer,
    "ebs": EBSAnalyzer,
}


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Cloud Cost Optimizer — Identify AWS cost savings opportunities."""
    pass


@cli.command()
@click.option("--profile", default="default", help="AWS profile name")
@click.option("--region", default="us-east-1", help="AWS region")
@click.option("--services", default="ec2,rds,s3,ebs", help="Comma-separated services to scan")
@click.option("--threshold", default=10.0, help="CPU threshold % for right-sizing")
@click.option("--days", default=14, type=int, help="Lookback period in days")
def scan(profile: str, region: str, services: str, threshold: float, days: int):
    """Run cost optimization scan across AWS services."""
    import boto3

    session = boto3.Session(profile_name=profile, region_name=region)
    collector = CloudWatchCollector(session=session, lookback_days=days)
    service_list = [s.strip() for s in services.split(",")]

    all_recommendations: list[Recommendation] = []

    with console.status("[bold green]Scanning AWS resources..."):
        for svc in service_list:
            if svc not in ANALYZER_MAP:
                console.print(f"[yellow]⚠ Unknown service: {svc}, skipping[/yellow]")
                continue
            analyzer = ANALYZER_MAP[svc](
                session=session, collector=collector, threshold=threshold
            )
            recommendations = analyzer.analyze()
            all_recommendations.extend(recommendations)

    _display_results(all_recommendations)


def _display_results(recommendations: list[Recommendation]):
    """Display recommendations as a rich table."""
    if not recommendations:
        console.print("[green]✓ No optimization opportunities found![/green]")
        return

    table = Table(title="Cost Optimization Recommendations", show_lines=True)
    table.add_column("Resource", style="cyan", max_width=25)
    table.add_column("Issue", style="white")
    table.add_column("Savings/mo", style="green", justify="right")
    table.add_column("Effort", style="yellow")
    table.add_column("Risk", style="red")

    total_savings = 0.0
    for rec in sorted(recommendations, key=lambda r: r.savings_monthly, reverse=True):
        table.add_row(
            rec.resource_id,
            rec.description,
            f"${rec.savings_monthly:.2f}",
            rec.effort.value,
            rec.risk.value,
        )
        total_savings += rec.savings_monthly

    console.print(table)
    console.print(
        f"\n[bold green]Total Potential Savings: "
        f"${total_savings:.2f}/month (${total_savings * 12:.2f}/year)[/bold green]"
    )


@cli.command()
@click.option("--profile", default="default", help="AWS profile name")
@click.option("--region", default="us-east-1", help="AWS region")
@click.option("--output", default="report.html", help="Output HTML file path")
@click.option("--days", default=14, type=int, help="Lookback period in days")
def report(profile: str, region: str, output: str, days: int):
    """Generate an HTML cost optimization report."""
    import boto3

    session = boto3.Session(profile_name=profile, region_name=region)
    collector = CloudWatchCollector(session=session, lookback_days=days)

    all_recommendations: list[Recommendation] = []
    for AnalyzerClass in ANALYZER_MAP.values():
        analyzer = AnalyzerClass(session=session, collector=collector, threshold=10.0)
        all_recommendations.extend(analyzer.analyze())

    generator = HTMLReportGenerator()
    html_content = generator.generate(
        recommendations=all_recommendations,
        generated_at=datetime.utcnow(),
        region=region,
    )

    with open(output, "w") as f:
        f.write(html_content)

    console.print(f"[green]✓ Report saved to {output}[/green]")
    console.print(f"  {len(all_recommendations)} recommendations found")


if __name__ == "__main__":
    cli()
