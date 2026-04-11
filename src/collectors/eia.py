"""
EIA (U.S. Energy Information Administration) Data Collector.

Pulls Henry Hub natural gas spot prices via the EIA API v2.
Requires EIA_API_KEY in .env (free registration at https://www.eia.gov/opendata/).

Usage:
    uv run python -m src.collectors.eia
"""

import logging

import pandas as pd
import requests

from src.config import EIA_API_KEY, DATA_RAW, PANEL_START, PANEL_END

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "eia"

# EIA API v2 series for Henry Hub natural gas spot price (daily)
HENRY_HUB_SERIES = "NG.RNGWHHD.D"


def collect_henry_hub(start: str = PANEL_START, end: str = PANEL_END) -> pd.DataFrame:
    """Fetch Henry Hub daily spot prices from EIA API v2."""
    if not EIA_API_KEY:
        raise ValueError("EIA_API_KEY not set in .env. Register at https://www.eia.gov/opendata/")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    checkpoint = OUTPUT_DIR / "henry_hub.parquet"

    if checkpoint.exists():
        logger.info("Loading cached Henry Hub data")
        return pd.read_parquet(checkpoint)

    url = "https://api.eia.gov/v2/natural-gas/pri/fut/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "daily",
        "data[0]": "value",
        "facets[series][]": "RNGWHHD",
        "start": start,
        "end": end,
        "sort[0][column]": "period",
        "sort[0][direction]": "asc",
        "length": 5000,
    }

    all_rows = []
    offset = 0

    while True:
        params["offset"] = offset
        logger.info(f"EIA API request, offset={offset}")

        resp = requests.get(url, params=params, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        records = data.get("response", {}).get("data", [])
        if not records:
            break

        all_rows.extend(records)
        offset += len(records)

        total = int(data.get("response", {}).get("total", 0))
        if offset >= total:
            break

    if not all_rows:
        logger.warning("No Henry Hub data returned")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    result = pd.DataFrame({
        "date": pd.to_datetime(df["period"]),
        "henry_hub_usd_mmbtu": pd.to_numeric(df["value"], errors="coerce"),
    }).dropna()

    result.to_parquet(checkpoint, index=False)
    logger.info(f"Saved {len(result)} Henry Hub daily records")
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect_henry_hub()
