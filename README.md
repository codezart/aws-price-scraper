# AWS Pricing Scraper

[![Python](https://img.shields.io/badge/python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://docs.astral.sh/uv/)
[![AWS Pricing API](https://img.shields.io/badge/AWS-Pricing%20API-FF9900?style=flat&logo=amazonaws&logoColor=white)](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-query-api.html)
[![Services](https://img.shields.io/badge/services-21%20AWS-232F3E?style=flat&logo=amazonaws&logoColor=white)](https://github.com)
[![Output](https://img.shields.io/badge/output-Excel%20%7C%20Google%20Sheets-217346?style=flat&logo=microsoftexcel&logoColor=white)](https://github.com)
[![pandas](https://img.shields.io/badge/pandas-3.0+-150458?style=flat&logo=pandas&logoColor=white)](https://pandas.pydata.org/)

Fetches On-Demand pricing for 21 AWS services across all regions via the [AWS Pricing API](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-query-api.html) and exports a **pivot table per service** — rows are resource types, columns are AWS regions, cells show `price (unit)`.

Output can be a local Excel file (no extra setup) or a Google Spreadsheet.

---

## Output format

Each service gets its own sheet/tab:

| instanceType | af-south-1 | ap-east-1 | ap-northeast-1 | … | us-east-1 | us-east-2 |
|---|---|---|---|---|---|---|
| c6g.large | 0.0932 (Hrs) | 0.124 (Hrs) | 0.0932 (Hrs) | … | 0.0768 (Hrs) | 0.0768 (Hrs) |
| c6g.xlarge | 0.1864 (Hrs) | 0.248 (Hrs) | 0.1864 (Hrs) | … | 0.1536 (Hrs) | 0.1536 (Hrs) |
| m7g.large | … | … | … | … | … | … |

Empty cells mean the resource is not available in that region.

---

## Services covered

| Sheet | AWS Service | Row key |
|---|---|---|
| EC2 | Amazon EC2 (Linux, On-Demand) | Instance type |
| RDS | Amazon RDS | Instance type + DB engine + deployment |
| S3 | Amazon S3 | Storage class + volume type |
| Lambda | AWS Lambda | Charge group |
| EKS | Amazon EKS | Charge group |
| ElastiCache | Amazon ElastiCache | Instance type + cache engine |
| CloudFront | Amazon CloudFront | Transfer type |
| DynamoDB | Amazon DynamoDB | Charge group |
| OpenSearch | Amazon OpenSearch Service | Instance type + storage type |
| Glue | AWS Glue | Charge group |
| SageMaker | Amazon SageMaker | Instance type + component |
| SNS | Amazon SNS | Group + delivery protocol |
| SQS | Amazon SQS | Group + queue type |
| Redshift | Amazon Redshift | Instance type + storage media |
| Kinesis | Amazon Kinesis | Charge group |
| ECR | Amazon ECR | Storage class |
| EFS | Amazon EFS | Storage class + throughput class |
| VPC | Amazon VPC | Charge group |
| DataTransfer | AWS Data Transfer | Destination + transfer type |
| CloudWatch | Amazon CloudWatch | Charge group |
| CloudMap | AWS Cloud Map | Charge type |

---

## Prerequisites

- **Python 3.11+** and [uv](https://docs.astral.sh/uv/)
- **AWS credentials** with `pricing:GetProducts` and `pricing:DescribeServices` permissions
- *(Optional)* A Google Cloud service account for Sheets output

### Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### AWS permissions

Attach this policy to your IAM user or role:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "pricing:GetProducts",
      "pricing:DescribeServices"
    ],
    "Resource": "*"
  }]
}
```

---

## Quick start

```bash
# 1. Clone and install dependencies
git clone <repo-url>
cd aws-pricing-scraper
uv sync

# 2. Configure
cp .env.example .env
# Edit .env — at minimum set AWS credentials if not using ~/.aws/credentials

# 3. Test with one service
SERVICES=AmazonEKS uv run main.py

# 4. Full run (all 21 services → aws_pricing.xlsx)
uv run main.py
```

---

## Configuration

All options are set via environment variables (copy `.env.example` to `.env`).

| Variable | Default | Description |
|---|---|---|
| `AWS_ACCESS_KEY_ID` | — | AWS access key (optional if using `~/.aws/credentials`) |
| `AWS_SECRET_ACCESS_KEY` | — | AWS secret key (optional if using `~/.aws/credentials`) |
| `EXCEL_OUTPUT` | `aws_pricing.xlsx` | Local Excel output filename |
| `SPREADSHEET_ID` | — | Google Spreadsheet ID — if set, output goes to Google Sheets instead of Excel |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | `credentials/service_account.json` | Path to Google service account credentials |
| `CACHE_MAX_AGE_HOURS` | `24` | How long to cache API responses. Set to `0` to always re-fetch |
| `EC2_LINUX_ONLY` | `true` | Restrict EC2 to Linux OS (~7k rows vs ~25k rows) |
| `SERVICES` | *(all 21)* | Comma-separated service codes to run, e.g. `AmazonEC2,AmazonRDS` |

---

## Google Sheets output

1. Create a Google Cloud project and enable the **Google Sheets API**
2. Create a **Service Account** and download the JSON key
3. Place the JSON file at `credentials/service_account.json` (or set `GOOGLE_SERVICE_ACCOUNT_JSON`)
4. Create a Google Spreadsheet and share it with the service account email (**Editor** role)
5. Copy the spreadsheet ID from the URL and set `SPREADSHEET_ID` in `.env`

```
https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit
```

6. Run:

```bash
uv run main.py
```

---

## Usage examples

```bash
# Run a single service
SERVICES=AmazonEC2 uv run main.py

# Run multiple specific services
SERVICES=AmazonEC2,AmazonRDS,AmazonS3 uv run main.py

# Force re-fetch (ignore cache)
CACHE_MAX_AGE_HOURS=0 uv run main.py

# Include all EC2 operating systems (not just Linux)
EC2_LINUX_ONLY=false uv run main.py

# Custom output filename
EXCEL_OUTPUT=pricing_march_2026.xlsx uv run main.py
```

---

## Project structure

```
aws-pricing-scraper/
├── main.py                  # Entry point — orchestrates fetch → parse → write
├── config.py                # Service registry (21 services, key attributes, filters)
├── scraper/
│   ├── __init__.py          # CacheManager — gzip cache with TTL
│   ├── aws_pricing.py       # AWSPricingClient + PricingParser (pivot output)
│   └── regions.py           # AWS location string → region code mapping
├── output/
│   ├── excel.py             # ExcelWriter — styled .xlsx with auto-sized columns
│   └── google_sheets.py     # GoogleSheetsWriter — rate-limited gspread writer
├── credentials/             # Place your Google service account JSON here (gitignored)
├── cache/                   # Auto-created — gzip-cached API responses (gitignored)
├── pyproject.toml           # Dependencies managed by uv
└── .env.example             # Environment variable template
```

---

## Notes

- **Caching** — API responses are cached in `cache/` as gzip-compressed JSON. Delete a file (e.g. `cache/AmazonEC2.json.gz`) to force a refresh for that service.
- **EC2 scale** — Without filters, EC2 has ~75k SKUs. With `EC2_LINUX_ONLY=true` (default) and the standard filters (shared tenancy, AWS regions only), this drops to ~7k rows.
- **Pricing API region** — The AWS Pricing API endpoint only exists in `us-east-1`. This is hardcoded internally; your `AWS_DEFAULT_REGION` has no effect.
- **Tiered pricing** — For services with tiered pricing (e.g. S3, Lambda), only the first pricing dimension per row/region is shown.
- **New AWS regions** — Regions added after this project was last updated will appear with their full location string as the column header (e.g. `"Asia Pacific (New Region)"`) rather than a short code.
