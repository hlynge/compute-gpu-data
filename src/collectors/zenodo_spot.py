"""
Zenodo AWS Spot Price History Downloader.

Downloads and filters historical spot price data from Zenodo archives.
Source: https://zenodo.org/records/14254112 (2022-2024)

Usage:
    uv run python -m src.collectors.zenodo_spot
"""

import io
import logging

import pandas as pd
import requests
import zstandard

from src.config import INSTANCE_TYPES, DATA_RAW

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "aws_spot"

# Zenodo files covering 2022-2024
ZENODO_FILES = [
    "2022.tsv.zst",
    "2023.tsv.zst",
    "2024-01.tsv.zst",
    "2024-02.tsv.zst",
    "2024-03.tsv.zst",
    "2024-04.tsv.zst",
    "2024-05.tsv.zst",
    "2024-06.tsv.zst",
    "2024-07.tsv.zst",
    "2024-08.tsv.zst",
    "2024-09.tsv.zst",
    "2024-10.tsv.zst",
    "2024-11.tsv.zst",
]

BASE_URL = "https://zenodo.org/api/records/14254112/files"

# Map Zenodo AZ IDs to AWS region names
# Zenodo uses global AZ IDs like "use1-az1" -> us-east-1
AZ_PREFIX_TO_REGION = {
    "use1": "us-east-1",
    "usw2": "us-west-2",
    "euw1": "eu-west-1",
    "euc1": "eu-central-1",
    "apne1": "ap-northeast-1",
    "apse1": "ap-southeast-1",
}


def _az_to_region(az_id: str) -> str | None:
    """Convert Zenodo AZ global ID to AWS region name."""
    for prefix, region in AZ_PREFIX_TO_REGION.items():
        if az_id.startswith(prefix):
            return region
    return None


def download_and_filter(filename: str) -> pd.DataFrame:
    """Download a single Zenodo file and filter to GPU instance types."""
    checkpoint = OUTPUT_DIR / f"zenodo_{filename.replace('.tsv.zst', '')}.parquet"
    if checkpoint.exists():
        logger.info(f"Loading cached {filename}")
        return pd.read_parquet(checkpoint)

    url = f"{BASE_URL}/{filename}/content"
    logger.info(f"Downloading {filename}...")

    resp = requests.get(url, timeout=300, stream=True)
    resp.raise_for_status()

    # Decompress zstandard
    dctx = zstandard.ZstdDecompressor()
    decompressed = dctx.decompress(resp.content, max_output_size=2 * 1024 * 1024 * 1024)

    # Parse TSV — columns: az_id, instance_type, os, price, timestamp
    df = pd.read_csv(
        io.BytesIO(decompressed),
        sep="\t",
        header=None,
        names=["availability_zone", "instance_type", "os", "spot_price_usd", "timestamp_utc"],
    )

    # Filter to our GPU instance types and Linux
    df = df[df["instance_type"].isin(INSTANCE_TYPES)]
    df = df[df["os"] == "Linux/UNIX"]

    if df.empty:
        logger.warning(f"No GPU instances found in {filename}")
        return pd.DataFrame()

    # Map AZ to region
    df["region"] = df["availability_zone"].apply(_az_to_region)
    df = df[df["region"].notna()]

    # Clean up
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    df["spot_price_usd"] = pd.to_numeric(df["spot_price_usd"], errors="coerce")
    df = df[["timestamp_utc", "region", "availability_zone", "instance_type", "spot_price_usd"]]

    # Checkpoint
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(checkpoint, index=False)
    logger.info(f"  {filename}: {len(df)} GPU records (filtered from full dataset)")
    return df


def collect_all():
    """Download all Zenodo files and combine with existing API data."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = []

    for filename in ZENODO_FILES:
        try:
            df = download_and_filter(filename)
            if not df.empty:
                frames.append(df)
        except Exception as e:
            logger.error(f"Failed to process {filename}: {e}")
            continue

    if not frames:
        logger.warning("No Zenodo data collected")
        return pd.DataFrame()

    zenodo = pd.concat(frames, ignore_index=True)
    logger.info(f"Zenodo total: {len(zenodo)} GPU spot price records")

    # Load existing API data and combine
    api_path = OUTPUT_DIR / "all_regions.parquet"
    if api_path.exists():
        api_data = pd.read_parquet(api_path)
        combined = pd.concat([zenodo, api_data], ignore_index=True)
        combined = combined.drop_duplicates(
            subset=["timestamp_utc", "availability_zone", "instance_type"]
        )
        combined = combined.sort_values(["region", "instance_type", "timestamp_utc"])
    else:
        combined = zenodo

    # Save combined dataset
    combined.to_parquet(api_path, index=False)
    logger.info(
        f"Combined dataset: {len(combined)} rows, "
        f"{combined['timestamp_utc'].min()} to {combined['timestamp_utc'].max()}"
    )
    return combined


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect_all()
