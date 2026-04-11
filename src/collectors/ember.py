"""
Ember European Wholesale Electricity Price Loader.

Loads monthly day-ahead electricity prices from Ember's public dataset.
Source: https://ember-energy.org/data/european-wholesale-electricity-price-data/

This serves as a fallback while ENTSO-E API access is pending.
Monthly resolution — can be replaced with hourly ENTSO-E data later.

Usage:
    uv run python -m src.collectors.ember
"""

import logging

import pandas as pd

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "entsoe"

# Map countries to our market identifiers
COUNTRY_TO_MARKET = {
    "Germany": "DE_LU",
    "Ireland": "IE_SEM",
}


def load_ember() -> pd.DataFrame:
    """Load and filter Ember monthly electricity prices for our markets."""
    csv_path = OUTPUT_DIR / "ember_monthly.csv"
    if not csv_path.exists():
        logger.error(f"Ember CSV not found at {csv_path}")
        return pd.DataFrame()

    df = pd.read_csv(csv_path)

    # Filter to our countries
    df = df[df["Country"].isin(COUNTRY_TO_MARKET.keys())].copy()
    df["market"] = df["Country"].map(COUNTRY_TO_MARKET)
    df["timestamp_utc"] = pd.to_datetime(df["Date"], utc=True)
    df["price_eur_mwh"] = pd.to_numeric(df["Price (EUR/MWhe)"], errors="coerce")

    result = df[["timestamp_utc", "market", "price_eur_mwh"]].dropna()

    # Save as parquet (same format as ENTSO-E collector output)
    output_path = OUTPUT_DIR / "all_zones.parquet"
    result.to_parquet(output_path, index=False)
    logger.info(f"Saved {len(result)} monthly European electricity price records")

    for market in result["market"].unique():
        sub = result[result["market"] == market]
        logger.info(f"  {market}: {len(sub)} months, {sub['timestamp_utc'].min().date()} to {sub['timestamp_utc'].max().date()}")

    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_ember()
