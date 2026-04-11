"""
PJM Electricity Price Parser.

Parses manually downloaded CSV files from PJM Data Miner 2.
User should download real-time LMP data for the DOM zone from:
    https://dataminer2.pjm.com/feed/rt_hrl_lmps

Download instructions:
    1. Go to https://dataminer2.pjm.com/feed/rt_hrl_lmps
    2. Set filters: pnode_id = 51217 (DOM zone aggregate)
    3. Set date range as needed (download in yearly chunks)
    4. Export as CSV
    5. Place CSVs in data/raw/pjm/

Usage:
    uv run python -m src.collectors.pjm
"""

import logging

import pandas as pd

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
INPUT_DIR = DATA_RAW / "pjm"
OUTPUT_DIR = DATA_RAW / "pjm"


def parse_pjm_csvs() -> pd.DataFrame:
    """Parse all PJM CSV files in the input directory."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(INPUT_DIR.glob("*.csv"))
    if not csv_files:
        logger.warning(
            f"No CSV files found in {INPUT_DIR}. "
            "Download from https://dataminer2.pjm.com/feed/rt_hrl_lmps"
        )
        return pd.DataFrame()

    frames = []
    for csv_path in csv_files:
        logger.info(f"Parsing {csv_path.name}")
        df = pd.read_csv(csv_path)

        # PJM CSVs typically have columns like:
        # datetime_beginning_ept, datetime_beginning_utc, pnode_id, pnode_name,
        # voltage, equipment, type, zone, system_energy_price_rt,
        # total_lmp_rt, congestion_price_rt, marginal_loss_price_rt
        utc_col = None
        for candidate in ["datetime_beginning_utc", "datetime_beginning_ept"]:
            if candidate in df.columns:
                utc_col = candidate
                break

        if utc_col is None:
            logger.warning(f"No recognized datetime column in {csv_path.name}, skipping")
            continue

        price_col = None
        for candidate in ["total_lmp_rt", "system_energy_price_rt", "total_lmp_da"]:
            if candidate in df.columns:
                price_col = candidate
                break

        if price_col is None:
            logger.warning(f"No recognized price column in {csv_path.name}, skipping")
            continue

        parsed = pd.DataFrame({
            "timestamp_local": pd.to_datetime(df[utc_col]),
            "price_usd_mwh": pd.to_numeric(df[price_col], errors="coerce"),
        })

        # If using EPT (Eastern Prevailing Time), convert to UTC
        if "ept" in utc_col:
            parsed["timestamp_utc"] = parsed["timestamp_local"].dt.tz_localize(
                "US/Eastern", ambiguous="infer", nonexistent="shift_forward"
            ).dt.tz_convert("UTC")
        else:
            parsed["timestamp_utc"] = parsed["timestamp_local"].dt.tz_localize("UTC")

        parsed["market"] = "PJM"
        frames.append(parsed[["timestamp_utc", "market", "price_usd_mwh"]])

    if not frames:
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True)
    combined = combined.dropna(subset=["price_usd_mwh"])

    # Aggregate to hourly (PJM can be 5-min)
    combined = combined.set_index("timestamp_utc")
    hourly = combined.groupby("market").resample("1h")["price_usd_mwh"].mean().reset_index()

    output_path = OUTPUT_DIR / "pjm_hourly.parquet"
    hourly.to_parquet(output_path, index=False)
    logger.info(f"Saved {len(hourly)} hourly PJM records")
    return hourly


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parse_pjm_csvs()
