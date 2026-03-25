"""
AWS Pricing API client and parser.

AWSPricingClient  — fetches raw product JSON strings via get_products().
PricingParser     — parses raw strings into a pivoted DataFrame where:
                    rows    = resource identifiers (e.g. instance type)
                    columns = AWS region codes
                    values  = "price (unit)" e.g. "0.096 (Hrs)"

IMPORTANT: The AWS Pricing API endpoint is ONLY available in us-east-1.
           The boto3 client is hardcoded to that region regardless of the
           caller's AWS_DEFAULT_REGION.
"""

import json
import logging

import boto3
import pandas as pd
from tqdm import tqdm

from config import ServiceConfig
from scraper.regions import location_to_region_code

logger = logging.getLogger(__name__)


class AWSPricingClient:
    def __init__(self, session: boto3.Session | None = None):
        if session is None:
            session = boto3.Session()
        # Pricing API endpoint only exists in us-east-1
        self.client = session.client("pricing", region_name="us-east-1")

    def fetch_service(
        self,
        service_code: str,
        filters: list[tuple[str, str]],
        show_progress: bool = True,
    ) -> list[str]:
        """
        Returns all product JSON strings for the given service code.
        Each string is a raw JSON object that can be parsed by PricingParser.
        """
        built_filters = [
            {"Type": "TERM_MATCH", "Field": field, "Value": value}
            for field, value in filters
        ]

        paginator = self.client.get_paginator("get_products")
        page_iterator = paginator.paginate(
            ServiceCode=service_code,
            Filters=built_filters,
            FormatVersion="aws_v1",
            PaginationConfig={"PageSize": 100},
        )

        items: list[str] = []
        page_iter = tqdm(
            page_iterator,
            desc=f"  Fetching {service_code}",
            unit="page",
            disable=not show_progress,
        )
        for page in page_iter:
            items.extend(page.get("PriceList", []))
            page_iter.set_postfix(total=len(items))

        logger.info(f"Fetched {len(items)} raw items for {service_code}")
        return items


def _fmt_price(price: float, unit: str) -> str:
    """Formats a price + unit as a readable cell value, e.g. '0.096 (Hrs)'."""
    # Strip trailing zeros while keeping enough precision
    price_str = f"{price:.10f}".rstrip("0").rstrip(".")
    return f"{price_str} ({unit})" if unit else price_str


class PricingParser:
    def parse(
        self,
        raw_items: list[str],
        service_config: ServiceConfig,
    ) -> pd.DataFrame:
        """
        Parses raw product JSON strings into a pivoted DataFrame:
          rows    = one per unique combination of key_attrs
          columns = one per AWS region code (sorted)
          values  = "price (unit)" string, e.g. "0.096 (Hrs)"

        For services with tiered pricing (e.g. S3), only the first
        pricing dimension per key+region combination is kept.
        """
        rows: list[dict] = []

        for raw_str in raw_items:
            try:
                item = json.loads(raw_str)
            except json.JSONDecodeError as exc:
                logger.warning(f"Failed to parse JSON item: {exc}")
                continue

            attrs: dict = item.get("product", {}).get("attributes", {})
            on_demand: dict = item.get("terms", {}).get("OnDemand", {})

            if not on_demand:
                continue

            location = attrs.get("location", "")
            region = location_to_region_code(location)

            for offer in on_demand.values():
                for dim in offer.get("priceDimensions", {}).values():
                    price_str = dim.get("pricePerUnit", {}).get("USD")
                    if price_str is None:
                        continue
                    try:
                        price = float(price_str)
                    except ValueError:
                        continue

                    row: dict = {
                        attr: attrs.get(attr, "")
                        for attr in service_config.key_attrs
                    }
                    row["_region"] = region
                    row["_cell"] = _fmt_price(price, dim.get("unit", ""))
                    rows.append(row)

        if not rows:
            logger.warning(
                f"No On-Demand pricing rows found for {service_config.service_code}"
            )
            return pd.DataFrame()

        flat = pd.DataFrame(rows)
        key_cols = [c for c in service_config.key_attrs if c in flat.columns]

        # Pivot: key_attrs → rows, region → columns, cell value → values.
        # .first() keeps the first pricing dimension when duplicates exist
        # (e.g. tiered pricing for S3 — first tier is shown).
        pivot = (
            flat.groupby(key_cols + ["_region"])["_cell"]
            .first()
            .unstack("_region")
            .reset_index()
        )
        pivot.columns.name = None

        # Sort region columns alphabetically so they appear in a consistent order
        region_cols = sorted(c for c in pivot.columns if c not in key_cols)
        pivot = pivot[key_cols + region_cols]

        # Sort rows by the first key attribute
        if key_cols:
            pivot = pivot.sort_values(key_cols, ignore_index=True)

        logger.info(
            f"Parsed {service_config.service_code}: "
            f"{len(pivot)} rows × {len(region_cols)} regions"
        )
        return pivot
