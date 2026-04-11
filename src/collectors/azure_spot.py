"""
Azure Spot VM Price Collector.

Pulls current GPU spot VM prices across all Azure regions via the
Azure Retail Prices API (free, no authentication).

Azure spot pricing is posted (not market-driven like AWS) and changes
quarterly. This gives us a cross-sectional test: do regions with higher
electricity costs have higher GPU spot prices?

Usage:
    uv run python -m src.collectors.azure_spot
"""

import logging
import time

import pandas as pd
import requests

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "azure_spot"

# GPU VM families to collect
GPU_FAMILIES = [
    ("NCSv3", "V100"),           # NVIDIA V100 (comparable to AWS p3)
    ("NCasT4v3", "T4"),          # NVIDIA T4
    ("NCADSxlA100v4", "A100"),   # NVIDIA A100
    ("NCadsH100v5", "H100"),     # NVIDIA H100
]

# Azure region to electricity market mapping
AZURE_REGION_TO_ELEC_MARKET = {
    # US
    "eastus": "PJM",
    "eastus2": "PJM",
    "centralus": "MISO",
    "westus": "CAISO",
    "westus2": "CAISO",
    "westus3": "CAISO",
    "southcentralus": "ERCOT",
    # Europe
    "northeurope": "IE_SEM",      # Ireland
    "westeurope": "NL",           # Netherlands
    "uksouth": "GB",
    "francecentral": "FR",
    "germanywestcentral": "DE_LU",
    "switzerlandnorth": "CH",
    # Asia-Pacific
    "eastasia": "HK",
    "southeastasia": "SGP",
    "japaneast": "JEPX",
    "koreacentral": "KR",
    "australiaeast": "AU",
    "centralindia": "IN",
    # Other
    "canadacentral": "CA",
    "brazilsouth": "BR",
}

# Approximate 2024 industrial electricity prices (USD/MWh) by market
# Source: IEA, Eurostat, EIA — representative annual averages
ELEC_PRICES_2024 = {
    "PJM": 45,
    "MISO": 40,
    "CAISO": 55,
    "ERCOT": 38,
    "IE_SEM": 95,
    "NL": 85,
    "GB": 90,
    "FR": 65,
    "DE_LU": 80,
    "CH": 75,
    "HK": 120,
    "SGP": 110,
    "JEPX": 85,
    "KR": 75,
    "AU": 70,
    "IN": 60,
    "CA": 50,
    "BR": 80,
}


def collect_all() -> pd.DataFrame:
    """Pull all GPU spot prices from Azure Retail Prices API."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_rows = []
    for family_name, gpu_label in GPU_FAMILIES:
        logger.info(f"Fetching Azure {family_name} ({gpu_label}) spot prices...")
        rows = _fetch_family(family_name, gpu_label)
        all_rows.extend(rows)
        time.sleep(0.5)  # Be polite

    if not all_rows:
        logger.warning("No Azure spot data collected")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)

    # Map to electricity markets and prices
    df["elec_market"] = df["region"].map(AZURE_REGION_TO_ELEC_MARKET)
    df["elec_price_usd_mwh"] = df["elec_market"].map(ELEC_PRICES_2024)

    output_path = OUTPUT_DIR / "azure_gpu_spot.parquet"
    df.to_parquet(output_path, index=False)
    logger.info(f"Saved {len(df)} Azure GPU spot price records across {df.region.nunique()} regions")

    return df


def _fetch_family(family_name: str, gpu_label: str) -> list[dict]:
    """Fetch spot prices for a GPU VM family across all regions."""
    rows = []
    url = "https://prices.azure.com/api/retail/prices"
    params = {
        "$filter": (
            f"serviceName eq 'Virtual Machines' "
            f"and priceType eq 'Consumption' "
            f"and contains(skuName, 'Spot') "
            f"and contains(productName, '{family_name}') "
            f"and contains(productName, 'Windows') eq false"
        ),
        "$top": 100,
    }

    while True:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("Items", []):
            if "Windows" in item.get("productName", ""):
                continue
            rows.append({
                "provider": "Azure",
                "gpu_family": gpu_label,
                "sku_name": item["skuName"],
                "arm_sku": item["armSkuName"],
                "region": item["armRegionName"],
                "location": item["location"],
                "spot_price_usd": item["retailPrice"],
                "effective_date": item["effectiveStartDate"],
                "meter_name": item["meterName"],
                "product_name": item["productName"],
            })

        next_link = data.get("NextPageLink")
        if not next_link:
            break
        url = next_link
        params = {}  # NextPageLink includes params

    logger.info(f"  {family_name}: {len(rows)} spot prices")
    return rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    df = collect_all()
    if not df.empty:
        print(f"\nSummary:")
        print(f"  GPU families: {sorted(df.gpu_family.unique())}")
        print(f"  Regions: {df.region.nunique()}")
        print(f"  Total prices: {len(df)}")
        print(f"\nMean spot price by GPU family:")
        print(df.groupby("gpu_family")["spot_price_usd"].agg(["mean", "min", "max", "count"]).to_string())
        print(f"\nRegions with electricity market mapping: {df.elec_market.notna().sum()} / {len(df)}")
