"""
Google Cloud Platform GPU Price Collector.

Pulls GPU pricing from the GCP Cloud Billing Catalog API.
Requires GCP_API_KEY in .env (free, from Google Cloud console).

Usage:
    uv run python -m src.collectors.gcp_spot
"""

import logging
import os
from datetime import datetime, timezone

import pandas as pd
import requests
from dotenv import load_dotenv

from src.config import DATA_RAW

load_dotenv()
logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "gcp_spot"

GCP_API_KEY = os.getenv("GCP_API_KEY")
CATALOG_URL = "https://cloudbilling.googleapis.com/v1/services/6F81-5844-456A/skus"

# GPU SKU descriptions we're looking for
GPU_KEYWORDS = [
    "Nvidia Tesla V100",
    "Nvidia Tesla T4",
    "Nvidia Tesla A100",
    "Nvidia A100",
    "Nvidia Tesla P100",
    "Nvidia L4",
    "Nvidia H100",
]

# GCP region to electricity market mapping
GCP_REGION_TO_MARKET = {
    "us-east4": "PJM",
    "us-east1": "PJM",
    "us-central1": "MISO",
    "us-west1": "CAISO",
    "us-west2": "CAISO",
    "us-west4": "CAISO",
    "us-south1": "ERCOT",
    "europe-west1": "NL",       # Belgium
    "europe-west2": "GB",       # London
    "europe-west3": "DE_LU",    # Frankfurt
    "europe-west4": "NL",       # Netherlands
    "europe-north1": "FI",      # Finland
    "europe-west6": "CH",       # Zurich
    "asia-northeast1": "JEPX",  # Tokyo
    "asia-northeast3": "KR",    # Seoul
    "asia-southeast1": "SGP",   # Singapore
    "asia-east1": "TW",         # Taiwan
    "australia-southeast1": "AU",
}


def collect_snapshot() -> pd.DataFrame:
    """Pull current GCP GPU pricing across all regions."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    snapshot_time = datetime.now(timezone.utc)

    if not GCP_API_KEY:
        logger.warning("GCP_API_KEY not set in .env — skipping GCP collection")
        return pd.DataFrame()

    logger.info("Fetching GCP GPU pricing from Billing Catalog...")

    all_skus = []
    url = CATALOG_URL
    params = {"key": GCP_API_KEY, "pageSize": 5000}

    while url:
        try:
            resp = requests.get(url, params=params, timeout=60)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as e:
            logger.error(f"GCP API request failed: {e}")
            break

        skus = data.get("skus", [])
        all_skus.extend(skus)

        next_token = data.get("nextPageToken")
        if next_token:
            params["pageToken"] = next_token
        else:
            break

    logger.info(f"  Fetched {len(all_skus)} total SKUs")

    # Filter to GPU SKUs
    rows = []
    for sku in all_skus:
        desc = sku.get("description", "")
        category = sku.get("category", {})

        # Check if this is a GPU SKU
        is_gpu = any(kw.lower() in desc.lower() for kw in GPU_KEYWORDS)
        if not is_gpu:
            continue

        is_spot = "spot" in desc.lower() or "preemptible" in desc.lower()

        # Extract pricing
        pricing_info = sku.get("pricingInfo", [{}])[0]
        pricing_expr = pricing_info.get("pricingExpression", {})
        tiered_rates = pricing_expr.get("tieredRates", [{}])

        if not tiered_rates:
            continue

        # Take the first rate
        rate = tiered_rates[-1]  # Last tier is usually the relevant one
        unit_price = rate.get("unitPrice", {})
        nanos = int(unit_price.get("nanos", 0))
        units = int(unit_price.get("units", 0))
        price = units + nanos / 1e9

        if price <= 0:
            continue

        # Extract regions
        regions = sku.get("serviceRegions", [])
        for region in regions:
            rows.append({
                "snapshot_utc": snapshot_time,
                "provider": "GCP",
                "sku_id": sku.get("skuId"),
                "description": desc,
                "gpu_name": _extract_gpu_name(desc),
                "region": region,
                "is_spot": is_spot,
                "price_per_hr": price,
                "currency": unit_price.get("currencyCode", "USD"),
                "usage_unit": pricing_expr.get("usageUnit", ""),
                "resource_group": category.get("resourceGroup", ""),
            })

    if not rows:
        logger.warning("No GPU SKUs found in GCP catalog")
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["elec_market"] = df["region"].map(GCP_REGION_TO_MARKET)

    date_str = snapshot_time.strftime("%Y-%m-%d")
    snapshot_path = OUTPUT_DIR / f"snapshot_{date_str}.parquet"
    df.to_parquet(snapshot_path, index=False)
    logger.info(f"  Saved {len(df)} GCP GPU prices ({df.is_spot.sum()} spot)")

    return df


def _extract_gpu_name(description: str) -> str:
    """Extract GPU model name from SKU description."""
    desc = description.lower()
    if "h100" in desc:
        return "H100"
    if "a100" in desc:
        return "A100"
    if "l4" in desc:
        return "L4"
    if "t4" in desc:
        return "T4"
    if "v100" in desc:
        return "V100"
    if "p100" in desc:
        return "P100"
    return "Unknown"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    df = collect_snapshot()
    if not df.empty:
        print(f"\nGPU prices by type and spot status:")
        print(df.groupby(["gpu_name", "is_spot"])["price_per_hr"].agg(
            ["count", "mean", "min", "max"]
        ).round(4).to_string())
