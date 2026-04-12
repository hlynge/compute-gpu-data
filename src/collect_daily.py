"""
Daily Data Collection Orchestrator.

Runs all collectors and appends results to a growing dataset.
Designed to be called by GitHub Actions on a daily cron schedule.

Collectors:
  GPU Prices:   AWS, Vast.ai, RunPod, Azure, GCP
  Electricity:  CAISO, EIA (Henry Hub gas), TTF gas
  Controls:     Temperature (Open-Meteo)

Usage:
    uv run python -m src.collect_daily
"""

import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
DAILY_DIR = DATA_RAW / "daily"


def main():
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    logger.info(f"=== Daily collection: {today} ===")

    # ── GPU PRICES ──
    # AWS — collect and save a daily snapshot (the main file is gitignored)
    try:
        from src.collectors.aws_spot import collect_all as aws_collect
        logger.info("Collecting AWS spot prices...")
        aws_collect()
        # Save a daily snapshot that git can track
        aws_all = DATA_RAW / "aws_spot" / "all_regions.parquet"
        aws_daily_dir = DATA_RAW / "aws_spot" / "daily"
        aws_daily_dir.mkdir(parents=True, exist_ok=True)
        if aws_all.exists():
            import shutil
            shutil.copy2(aws_all, aws_daily_dir / f"snapshot_{today}.parquet")
            logger.info(f"  AWS daily snapshot saved")
    except Exception as e:
        logger.error(f"AWS collection failed: {e}")

    # Vast.ai
    try:
        from src.collectors.vastai import collect_snapshot as vastai_collect
        logger.info("Collecting Vast.ai snapshot...")
        vastai_collect()
    except Exception as e:
        logger.error(f"Vast.ai collection failed: {e}")

    # RunPod
    try:
        from src.collectors.runpod import collect_snapshot as runpod_collect
        logger.info("Collecting RunPod prices...")
        runpod_collect()
    except Exception as e:
        logger.error(f"RunPod collection failed: {e}")

    # Azure
    try:
        from src.collectors.azure_spot import collect_all as azure_collect
        logger.info("Collecting Azure spot prices...")
        azure_collect()
    except Exception as e:
        logger.error(f"Azure collection failed: {e}")

    # GCP
    try:
        from src.collectors.gcp_spot import collect_snapshot as gcp_collect
        logger.info("Collecting GCP prices...")
        gcp_collect()
    except Exception as e:
        logger.error(f"GCP collection failed: {e}")

    # ── ELECTRICITY ──
    # CAISO — delete cache to force fresh fetch of last 7 days
    try:
        from src.collectors.caiso import collect_all as caiso_collect
        logger.info("Collecting CAISO electricity...")
        from datetime import timedelta
        # Remove cache so it doesn't skip the fetch
        caiso_cache = DATA_RAW / "caiso" / "caiso_hourly.parquet"
        if caiso_cache.exists():
            caiso_cache.unlink()
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=7)
        df = caiso_collect(start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"))
        # Save as daily snapshot
        caiso_daily_dir = DATA_RAW / "caiso" / "daily"
        caiso_daily_dir.mkdir(parents=True, exist_ok=True)
        if not df.empty:
            df.to_parquet(caiso_daily_dir / f"snapshot_{today}.parquet", index=False)
            logger.info(f"  CAISO daily snapshot: {len(df)} rows")
    except Exception as e:
        logger.error(f"CAISO collection failed: {e}")

    # ENTSO-E (if token available)
    try:
        from src.config import ENTSOE_API_TOKEN
        if ENTSOE_API_TOKEN:
            from src.collectors.entsoe import collect_all as entsoe_collect
            logger.info("Collecting ENTSO-E electricity...")
            from datetime import timedelta
            end = datetime.now(timezone.utc)
            start = end - timedelta(days=7)
            entsoe_collect(start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"))
    except Exception as e:
        logger.error(f"ENTSO-E collection failed: {e}")

    # ── GAS PRICES ──
    # Henry Hub (EIA) — delete cache to force fresh fetch
    try:
        from src.collectors.eia import collect_henry_hub
        logger.info("Collecting Henry Hub gas prices...")
        eia_cache = DATA_RAW / "eia" / "henry_hub.parquet"
        if eia_cache.exists():
            eia_cache.unlink()
        collect_henry_hub()
    except Exception as e:
        logger.error(f"EIA collection failed: {e}")

    # TTF (Yahoo Finance)
    try:
        logger.info("Collecting TTF gas prices...")
        collect_ttf()
    except Exception as e:
        logger.error(f"TTF collection failed: {e}")

    # ── TEMPERATURE ──
    try:
        logger.info("Collecting temperature data...")
        collect_temperature()
    except Exception as e:
        logger.error(f"Temperature collection failed: {e}")

    logger.info("=== Daily collection complete ===")


def collect_ttf():
    """Pull TTF Dutch gas prices from Yahoo Finance."""
    output_dir = DATA_RAW / "ttf"
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "ttf_daily.parquet"

    # Always re-download full history (yfinance is fast, avoids gap issues)
    ttf = yf.download("TTF=F", start="2022-01-01", progress=False)
    if ttf.empty:
        logger.warning("No TTF data returned")
        return

    # Flatten multi-level columns from yfinance
    if isinstance(ttf.columns, pd.MultiIndex):
        ttf.columns = ttf.columns.get_level_values(0)

    df = pd.DataFrame({
        "date": ttf.index,
        "ttf_eur_mwh": ttf["Close"].values,
    }).dropna()

    df.to_parquet(path, index=False)
    logger.info(f"  TTF: {len(df)} daily records")


# Data centre cities for temperature collection
DC_CITIES = {
    "Ashburn_VA": (39.04, -77.49, "PJM"),         # AWS us-east-1, Azure eastus
    "The_Dalles_OR": (45.60, -121.18, "CAISO"),    # Google us-west1
    "San_Jose_CA": (37.34, -121.89, "CAISO"),      # AWS us-west-2 area
    "Dallas_TX": (32.78, -96.80, "ERCOT"),         # Azure southcentralus
    "Chicago_IL": (41.88, -87.63, "MISO"),         # Azure centralus
    "Dublin_IE": (53.35, -6.26, "IE_SEM"),         # AWS eu-west-1
    "Frankfurt_DE": (50.11, 8.68, "DE_LU"),        # AWS eu-central-1
    "Tokyo_JP": (35.68, 139.69, "JEPX"),           # AWS ap-northeast-1
    "Singapore_SG": (1.35, 103.82, "SGP"),         # AWS ap-southeast-1
    "Sydney_AU": (-33.87, 151.21, "AU"),            # Azure australiaeast
}


def collect_temperature():
    """Pull daily temperature from Open-Meteo API (free, no auth)."""
    output_dir = DATA_RAW / "weather"
    output_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    # Get last 7 days
    from datetime import timedelta
    start = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")

    rows = []
    for city, (lat, lon, market) in DC_CITIES.items():
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": "temperature_2m_mean,temperature_2m_max,temperature_2m_min",
                    "start_date": start,
                    "end_date": today,
                    "timezone": "UTC",
                },
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json().get("daily", {})
            dates = data.get("time", [])
            temps_mean = data.get("temperature_2m_mean", [])
            temps_max = data.get("temperature_2m_max", [])
            temps_min = data.get("temperature_2m_min", [])

            for i, date in enumerate(dates):
                rows.append({
                    "date": date,
                    "city": city,
                    "elec_market": market,
                    "temp_mean_c": temps_mean[i] if i < len(temps_mean) else None,
                    "temp_max_c": temps_max[i] if i < len(temps_max) else None,
                    "temp_min_c": temps_min[i] if i < len(temps_min) else None,
                })
        except Exception as e:
            logger.warning(f"  Weather fetch failed for {city}: {e}")

    if rows:
        df = pd.DataFrame(rows)
        # Append to existing
        path = output_dir / "temperature.parquet"
        if path.exists():
            existing = pd.read_parquet(path)
            df = pd.concat([existing, df]).drop_duplicates(subset=["date", "city"])
        df.to_parquet(path, index=False)
        logger.info(f"  Temperature: {len(rows)} records for {len(DC_CITIES)} cities")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
