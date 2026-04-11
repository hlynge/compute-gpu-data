"""
RunPod GPU Price Collector.

Pulls GPU pricing from RunPod's GraphQL API.
Requires RUNPOD_API_KEY in .env (free account registration).

No regional breakdown available — prices are global.
Useful for price level comparisons, not pass-through identification.

Usage:
    uv run python -m src.collectors.runpod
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
OUTPUT_DIR = DATA_RAW / "runpod"

RUNPOD_API_KEY = os.getenv("RUNPOD_API_KEY")
GRAPHQL_URL = "https://api.runpod.io/graphql"

QUERY = """
query {
  gpuTypes {
    id
    displayName
    memoryInGb
    securePrice
    communityPrice
    secureSpotPrice
    communitySpotPrice
  }
}
"""


def collect_snapshot() -> pd.DataFrame:
    """Take a snapshot of RunPod GPU pricing."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    snapshot_time = datetime.now(timezone.utc)

    if not RUNPOD_API_KEY:
        logger.warning("RUNPOD_API_KEY not set in .env — skipping RunPod collection")
        return pd.DataFrame()

    logger.info("Fetching RunPod GPU prices...")

    try:
        resp = requests.post(
            GRAPHQL_URL,
            json={"query": QUERY},
            headers={"Authorization": f"Bearer {RUNPOD_API_KEY}"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.error(f"RunPod API request failed: {e}")
        return pd.DataFrame()

    gpu_types = data.get("data", {}).get("gpuTypes", [])
    if not gpu_types:
        logger.warning("No GPU types returned from RunPod")
        return pd.DataFrame()

    rows = []
    for gpu in gpu_types:
        rows.append({
            "snapshot_utc": snapshot_time,
            "provider": "RunPod",
            "gpu_id": gpu.get("id"),
            "gpu_name": gpu.get("displayName"),
            "gpu_ram_gb": gpu.get("memoryInGb"),
            "secure_price": gpu.get("securePrice"),
            "community_price": gpu.get("communityPrice"),
            "secure_spot_price": gpu.get("secureSpotPrice"),
            "community_spot_price": gpu.get("communitySpotPrice"),
        })

    df = pd.DataFrame(rows)

    date_str = snapshot_time.strftime("%Y-%m-%d")
    snapshot_path = OUTPUT_DIR / f"snapshot_{date_str}.parquet"
    df.to_parquet(snapshot_path, index=False)
    logger.info(f"  Saved {len(df)} RunPod GPU prices")

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    df = collect_snapshot()
    if not df.empty:
        print(df[["gpu_name", "gpu_ram_gb", "secure_price", "community_spot_price"]].to_string())
