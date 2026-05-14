# Cloud Cost Optimizer

AWS cost analysis CLI that identifies savings opportunities across EC2, RDS, S3, and EBS resources.

## Features

- **EC2 Right-Sizing** — Detect over-provisioned instances using CloudWatch CPU/memory metrics
- **RDS Analysis** — Find idle databases and oversized instances
- **S3 Optimization** — Identify buckets missing lifecycle policies or intelligent tiering
- **EBS Savings** — Unattached volumes and gp2→gp3 migration candidates
- **HTML Reports** — Generate shareable reports with Jinja2 templates
- **Cost & Usage Reports** — Parse AWS CUR data for deep cost insights

## Sample Output

```
$ cloud-cost-optimizer scan --profile production

╔══════════════════════════════════════════════════════════════════════════════╗
║                        AWS Cost Optimization Report                         ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ Resource           │ Issue                  │ Savings/mo │ Effort │ Risk    ║
╠════════════════════╪════════════════════════╪════════════╪════════╪═════════╣
║ i-0a1b2c3d4e5f     │ Oversized (avg 4% CPU) │ $142.00    │ Low    │ Low     ║
║ i-9f8e7d6c5b4a     │ Oversized (avg 8% CPU) │ $89.50     │ Low    │ Medium  ║
║ vol-0123456789abc  │ Unattached EBS volume  │ $24.00     │ Low    │ Low     ║
║ vol-def0123456789  │ gp2 → gp3 migration   │ $18.40     │ Low    │ Low     ║
║ mydb-prod-replica  │ Idle RDS (0 conns/7d)  │ $385.00    │ Medium │ Medium  ║
║ s3://legacy-logs   │ No lifecycle policy    │ $67.00     │ Low    │ Low     ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ Total Potential Savings: $725.90/month ($8,710.80/year)                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

## Installation

```bash
pip install -e .
```

Or with Docker:

```bash
docker build -t cloud-cost-optimizer .
docker run --rm -v ~/.aws:/root/.aws cloud-cost-optimizer scan --profile default
```

## Usage

```bash
# Run full scan
cloud-cost-optimizer scan --profile production --region us-east-1

# Generate HTML report
cloud-cost-optimizer report --output report.html --days 14

# Scan specific services
cloud-cost-optimizer scan --services ec2,ebs --threshold 15
```

## Configuration

Set AWS credentials via environment variables, `~/.aws/credentials`, or IAM roles.

Required IAM permissions:
- `ec2:Describe*`
- `rds:Describe*`
- `s3:GetBucketLifecycle*`, `s3:ListAllMyBuckets`
- `cloudwatch:GetMetricStatistics`
- `ce:GetCostAndUsage`

## License

MIT
