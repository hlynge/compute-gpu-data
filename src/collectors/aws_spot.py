"""
AWS EC2 Spot Price History Collector.

Pulls GPU instance spot prices across regions using boto3.
Requires AWS credentials configured via `aws configure`.

Usage:
    uv run python -m src.collectors.aws_spot
"""

import time
import logging
from datetime import datetime, timezone

import boto3
import pandas as pd
from botocore.exceptions import ClientError

from src.config import (
    AWS_REGIONS, INSTANCE_TYPES, INSTANCE_LAUNCH_DATES,
    PANEL_START, PANEL_END, DATA_RAW,
)

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "aws_spot"


def collect_region(region: str, start: str = PANEL_START, end: str = PANEL_END) -> pd.DataFrame:
    """Pull spot price history for all GPU instance types in a single region.

    Implements exponential backoff and checkpoints per region.
    """
    checkpoint_path = OUTPUT_DIR / f"{region}.parquet"
    if checkpoint_path.exists():
        existing = pd.read_parquet(checkpoint_path)
        last_ts = existing["timestamp_utc"].max()
        start = last_ts.strftime("%Y-%m-%d")
        logger.info(f"Resuming {region} from {start} ({len(existing)} existing rows)")
    else:
        existing = None

    client = boto3.client("ec2", region_name=region)
    start_dt = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    end_dt = datetime.fromisoformat(end).replace(tzinfo=timezone.utc)

    all_rows = []
    for instance_type in INSTANCE_TYPES:
        logger.info(f"Collecting {region}/{instance_type}")
        rows = _fetch_spot_history(client, instance_type, start_dt, end_dt)
        all_rows.extend(rows)

    if not all_rows:
        logger.warning(f"No data for {region}")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    df["spot_price_usd"] = df["spot_price_usd"].astype(float)

    if existing is not None:
        df = pd.concat([existing, df]).drop_duplicates(
            subset=["timestamp_utc", "availability_zone", "instance_type"]
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(checkpoint_path, index=False)
    logger.info(f"Saved {len(df)} rows for {region}")
    return df


def _fetch_spot_history(
    client, instance_type: str, start_dt: datetime, end_dt: datetime
) -> list[dict]:
    """Paginate through spot price history with exponential backoff."""
    rows = []
    kwargs = {
        "InstanceTypes": [instance_type],
        "ProductDescriptions": ["Linux/UNIX"],
        "StartTime": start_dt,
        "EndTime": end_dt,
        "MaxResults": 1000,
    }
    retries = 0
    max_retries = 8

    while True:
        try:
            resp = client.describe_spot_price_history(**kwargs)
            retries = 0
        except ClientError as e:
            if e.response["Error"]["Code"] == "RequestLimitExceeded" and retries < max_retries:
                wait = 2 ** retries
                logger.warning(f"Throttled, waiting {wait}s")
                time.sleep(wait)
                retries += 1
                continue
            raise

        for item in resp["SpotPriceHistory"]:
            rows.append({
                "timestamp_utc": item["Timestamp"],
                "region": item["AvailabilityZone"][:-1],
                "availability_zone": item["AvailabilityZone"],
                "instance_type": item["InstanceType"],
                "spot_price_usd": item["SpotPrice"],
            })

        next_token = resp.get("NextToken")
        if not next_token:
            break
        kwargs["NextToken"] = next_token

    logger.info(f"  {instance_type}: {len(rows)} records")
    return rows


def add_launch_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Flag rows where instance type hadn't launched yet."""
    launch_dates = {k: pd.Timestamp(v, tz="UTC") for k, v in INSTANCE_LAUNCH_DATES.items()}
    df["instance_launched"] = df.apply(
        lambda r: r["timestamp_utc"] >= launch_dates.get(r["instance_type"], pd.Timestamp.min.tz_localize("UTC")),
        axis=1,
    )
    return df


def collect_all():
    """Collect spot prices for all configured regions."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for region in AWS_REGIONS:
        df = collect_region(region)
        if not df.empty:
            frames.append(df)

    if frames:
        combined = pd.concat(frames, ignore_index=True)
        combined = add_launch_flags(combined)
        combined.to_parquet(OUTPUT_DIR / "all_regions.parquet", index=False)
        logger.info(f"Combined dataset: {len(combined)} rows")
        return combined
    return pd.DataFrame()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect_all()
