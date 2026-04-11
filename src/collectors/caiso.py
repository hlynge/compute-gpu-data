"""
CAISO (California ISO) Electricity Price Collector.

Pulls day-ahead LMP prices from the CAISO OASIS API for the NP15 trading hub.
Free, no authentication required.

Usage:
    uv run python -m src.collectors.caiso
"""

import logging
from datetime import datetime, timedelta

import pandas as pd
import requests

from src.config import DATA_RAW, PANEL_START, PANEL_END

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "caiso"

OASIS_BASE = "http://oasis.caiso.com/oasisapi/SingleZip"
NODE = "TH_NP15_GEN-APND"  # NP15 trading hub


def _fetch_chunk(start_dt: datetime, end_dt: datetime) -> pd.DataFrame | None:
    """Fetch a single chunk of CAISO LMP data (max 31 days per request)."""
    params = {
        "queryname": "PRC_LMP",
        "startdatetime": start_dt.strftime("%Y%m%dT07:00-0000"),
        "enddatetime": end_dt.strftime("%Y%m%dT07:00-0000"),
        "version": "1",
        "market_run_id": "DAM",
        "node": NODE,
        "resultformat": "6",  # CSV
    }

    try:
        resp = requests.get(OASIS_BASE, params=params, timeout=120)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning(f"CAISO request failed for {start_dt.date()}: {e}")
        return None

    # OASIS returns a zip containing a CSV
    import io
    import zipfile

    try:
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            csv_name = zf.namelist()[0]
            with zf.open(csv_name) as f:
                df = pd.read_csv(f)
    except (zipfile.BadZipFile, IndexError):
        logger.warning(f"Invalid response for {start_dt.date()}, possibly no data")
        return None

    if df.empty:
        return None

    # Check required columns exist (format may differ for older data)
    required = {"LMP_TYPE", "INTERVALSTARTTIME_GMT", "MW"}
    if not required.issubset(set(df.columns)):
        logger.warning(
            f"Unexpected columns for {start_dt.date()}: {list(df.columns)}, skipping"
        )
        return None

    lmp = df[df["LMP_TYPE"] == "LMP"]
    if lmp.empty:
        return None

    return pd.DataFrame({
        "timestamp_utc": pd.to_datetime(lmp["INTERVALSTARTTIME_GMT"], utc=True),
        "market": "CAISO",
        "price_usd_mwh": pd.to_numeric(lmp["MW"], errors="coerce"),
    })


def collect_all(start: str = PANEL_START, end: str = PANEL_END) -> pd.DataFrame:
    """Collect CAISO day-ahead LMP, chunking into 30-day requests."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    checkpoint = OUTPUT_DIR / "caiso_hourly.parquet"
    if checkpoint.exists():
        logger.info("Loading cached CAISO data")
        return pd.read_parquet(checkpoint)

    start_dt = datetime.fromisoformat(start)
    end_dt = datetime.fromisoformat(end)
    chunk_days = 30

    frames = []
    current = start_dt
    while current < end_dt:
        chunk_end = min(current + timedelta(days=chunk_days), end_dt)
        logger.info(f"CAISO: {current.date()} to {chunk_end.date()}")
        df = _fetch_chunk(current, chunk_end)
        if df is not None:
            frames.append(df)
        current = chunk_end

    if not frames:
        logger.warning("No CAISO data collected")
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True).dropna(subset=["price_usd_mwh"])

    # Aggregate to hourly
    combined = combined.set_index("timestamp_utc")
    hourly = combined.groupby("market").resample("1h")["price_usd_mwh"].mean().reset_index()

    hourly.to_parquet(checkpoint, index=False)
    logger.info(f"Saved {len(hourly)} hourly CAISO records")
    return hourly


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect_all()
