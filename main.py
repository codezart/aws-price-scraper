"""
AWS Pricing Scraper
===================
Fetches On-Demand pricing for common AWS services via the AWS Pricing API
and writes the results to either:
  • A local Excel file (aws_pricing.xlsx)  — default, no extra setup needed
  • A Google Spreadsheet                   — set SPREADSHEET_ID + credentials

Usage
-----
1. uv sync                                 → installs dependencies into .venv
2. uv run main.py                          → produces aws_pricing.xlsx

To use Google Sheets instead:
1. Copy .env.example → .env and fill in SPREADSHEET_ID and
   GOOGLE_SERVICE_ACCOUNT_JSON.
2. Share the spreadsheet with the service account email (Editor role).
3. uv run main.py

Environment variables (see .env.example for full list)
-------------------------------------------------------
SPREADSHEET_ID               If set, output goes to Google Sheets
GOOGLE_SERVICE_ACCOUNT_JSON  Path to service account JSON (default: credentials/service_account.json)
EXCEL_OUTPUT                 Local Excel filename (default: aws_pricing.xlsx)
AWS_ACCESS_KEY_ID            Optional — uses ~/.aws/credentials if not set
AWS_SECRET_ACCESS_KEY        Optional — uses ~/.aws/credentials if not set
CACHE_MAX_AGE_HOURS          Cache TTL in hours (default 24; 0 = always re-fetch)
EC2_LINUX_ONLY               Limit EC2 to Linux to reduce row count (default true)
SERVICES                     Comma-separated service codes (blank = all 20)
"""

import logging
import os
import sys
from pathlib import Path

import boto3
from dotenv import load_dotenv
from tqdm import tqdm

from config import get_active_services
from scraper import CacheManager
from scraper.aws_pricing import AWSPricingClient, PricingParser
from output.excel import ExcelWriter
from output.google_sheets import GoogleSheetsWriter


def setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        level=getattr(logging, level, logging.INFO),
        stream=sys.stdout,
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("botocore").setLevel(logging.WARNING)
    logging.getLogger("boto3").setLevel(logging.WARNING)


def build_writer(logger: logging.Logger):
    """
    Returns (writer, is_google_sheets).
    Uses Google Sheets if SPREADSHEET_ID is set and credentials exist,
    otherwise falls back to local Excel.
    """
    spreadsheet_id = os.getenv("SPREADSHEET_ID", "").strip()
    credentials_path = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_JSON", "credentials/service_account.json"
    )

    if spreadsheet_id:
        if not Path(credentials_path).exists():
            logger.error(
                f"SPREADSHEET_ID is set but credentials file not found: {credentials_path}\n"
                "Either add the file or unset SPREADSHEET_ID to use Excel output."
            )
            sys.exit(1)
        logger.info(f"Output: Google Sheets (spreadsheet ID: {spreadsheet_id})")
        return (
            GoogleSheetsWriter(
                credentials_path=credentials_path,
                spreadsheet_id=spreadsheet_id,
            ),
            True,
        )

    excel_path = os.getenv("EXCEL_OUTPUT", "aws_pricing.xlsx")
    logger.info(f"Output: Excel → {excel_path}")
    return ExcelWriter(output_path=excel_path), False


def main() -> None:
    load_dotenv()
    setup_logging()
    logger = logging.getLogger(__name__)

    # --- Build writer (Excel or Google Sheets) ---
    writer, is_google = build_writer(logger)

    # --- Build scraping clients ---
    session = boto3.Session()
    pricing_client = AWSPricingClient(session)
    parser = PricingParser()
    cache = CacheManager(
        cache_dir=Path("cache"),
        max_age_hours=int(os.getenv("CACHE_MAX_AGE_HOURS", 24)),
    )

    # --- Services ---
    services = get_active_services()
    logger.info(f"Processing {len(services)} services: {[s.service_code for s in services]}")

    results: dict[str, list[str]] = {"success": [], "failed": []}

    service_bar = tqdm(services, desc="Services", unit="svc", position=0)
    for svc in service_bar:
        service_bar.set_description(f"[{svc.sheet_name}]")
        logger.info(f"--- {svc.service_code} ---")

        try:
            # 1. Fetch (cache-first)
            items = cache.get(svc.service_code)
            if items is None:
                items = pricing_client.fetch_service(
                    service_code=svc.service_code,
                    filters=svc.filters,
                    show_progress=True,
                )
                cache.set(svc.service_code, items)
            else:
                logger.info(f"Using cached data ({len(items)} items)")

            # 2. Parse
            df = parser.parse(items, svc)

            # 3. Write
            writer.write_service(svc.sheet_name, df)

            results["success"].append(svc.service_code)

        except KeyboardInterrupt:
            logger.warning("Interrupted by user")
            break
        except Exception:
            logger.exception(f"Failed to process {svc.service_code}")
            results["failed"].append(svc.service_code)

    # --- For Excel: save everything at the end ---
    if not is_google:
        output_path = writer.save()
        print(f"\nExcel file saved: {output_path.resolve()}")

    # --- Summary ---
    print("\n" + "=" * 50)
    print(f"Done. {len(results['success'])} succeeded, {len(results['failed'])} failed.")
    if results["success"]:
        print(f"  Succeeded: {', '.join(results['success'])}")
    if results["failed"]:
        print(f"  Failed:    {', '.join(results['failed'])}")
    print("=" * 50)


if __name__ == "__main__":
    main()
