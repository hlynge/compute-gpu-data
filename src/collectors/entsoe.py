"""
ENTSO-E Transparency Platform Collector.

Pulls day-ahead electricity prices for Ireland (IE-SEM) and Germany (DE-LU).
Requires ENTSOE_API_TOKEN in .env.

Usage:
    uv run python -m src.collectors.entsoe
"""

import logging

import pandas as pd
from entsoe import EntsoePandasClient

from src.config import ENTSOE_API_TOKEN, ENTSOE_ZONES, PANEL_START, PANEL_END, DATA_RAW

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "entsoe"


def collect_zone(zone_name: str, zone_code: str, start: str, end: str) -> pd.DataFrame:
    """Pull day-ahead prices for a single ENTSO-E bidding zone."""
    if not ENTSOE_API_TOKEN:
        raise ValueError("ENTSOE_API_TOKEN not set in .env")

    client = EntsoePandasClient(api_key=ENTSOE_API_TOKEN)
    start_ts = pd.Timestamp(start, tz="UTC")
    end_ts = pd.Timestamp(end, tz="UTC")

    logger.info(f"Fetching day-ahead prices for {zone_name} ({zone_code})")

    # entsoe-py returns a Series with DatetimeIndex in the zone's local time
    series = client.query_day_ahead_prices(zone_code, start=start_ts, end=end_ts)

    df = series.reset_index()
    df.columns = ["timestamp_local", "price_eur_mwh"]
    # Convert to UTC
    df["timestamp_utc"] = df["timestamp_local"].dt.tz_convert("UTC")
    df["market"] = zone_name
    df = df[["timestamp_utc", "market", "price_eur_mwh"]]

    return df


def collect_all(start: str = PANEL_START, end: str = PANEL_END):
    """Collect day-ahead prices for all configured ENTSO-E zones."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = []

    for zone_name, zone_code in ENTSOE_ZONES.items():
        checkpoint = OUTPUT_DIR / f"{zone_name}.parquet"
        if checkpoint.exists():
            existing = pd.read_parquet(checkpoint)
            last_ts = existing["timestamp_utc"].max()
            fetch_start = last_ts.strftime("%Y-%m-%d")
            logger.info(f"Resuming {zone_name} from {fetch_start} ({len(existing)} existing rows)")
            new_df = collect_zone(zone_name, zone_code, fetch_start, end)
            if not new_df.empty:
                df = pd.concat([existing, new_df]).drop_duplicates(subset=["timestamp_utc", "market"])
                df.to_parquet(checkpoint, index=False)
                logger.info(f"Updated {zone_name}: {len(df)} total rows (+{len(df)-len(existing)} new)")
            else:
                df = existing
                logger.info(f"No new data for {zone_name}")
        else:
            df = collect_zone(zone_name, zone_code, start, end)
            df.to_parquet(checkpoint, index=False)
            logger.info(f"Saved {len(df)} rows for {zone_name}")
        frames.append(df)

    if frames:
        combined = pd.concat(frames, ignore_index=True)
        combined.to_parquet(OUTPUT_DIR / "all_zones.parquet", index=False)
        return combined
    return pd.DataFrame()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect_all()
