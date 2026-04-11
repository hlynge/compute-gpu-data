"""
JEPX (Japan Electric Power Exchange) Price Collector.

Downloads spot market price CSVs from JEPX.
JEPX publishes 30-minute interval data in JST.

The JEPX website provides CSV downloads at:
    http://www.jepx.jp/english/market/

Download instructions:
    1. Go to http://www.jepx.jp/english/market/
    2. Select "Spot Market" -> "Trading Results"
    3. Download CSV files by date range
    4. Place CSVs in data/raw/jepx/

Usage:
    uv run python -m src.collectors.jepx
"""

import logging

import pandas as pd

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
INPUT_DIR = DATA_RAW / "jepx"
OUTPUT_DIR = DATA_RAW / "jepx"


def parse_jepx_csvs() -> pd.DataFrame:
    """Parse JEPX spot market CSV files."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(INPUT_DIR.glob("*.csv"))
    if not csv_files:
        logger.warning(
            f"No CSV files found in {INPUT_DIR}. "
            "Download from http://www.jepx.jp/english/market/"
        )
        return pd.DataFrame()

    frames = []
    for csv_path in csv_files:
        logger.info(f"Parsing {csv_path.name}")
        # JEPX CSVs vary in format; try common patterns
        try:
            df = pd.read_csv(csv_path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(csv_path, encoding="shift_jis")

        # Look for date and price columns
        # Common patterns: "Date", "Trading Date", "Spot Price", "Area Price"
        date_col = _find_column(df, ["date", "trading date", "delivery date"])
        time_col = _find_column(df, ["time", "period", "trading period"])
        price_col = _find_column(df, ["spot price", "area price", "system price", "price"])

        if date_col is None or price_col is None:
            logger.warning(f"Could not identify columns in {csv_path.name}: {list(df.columns)}")
            continue

        if time_col is not None:
            timestamps = pd.to_datetime(df[date_col].astype(str) + " " + df[time_col].astype(str))
        else:
            timestamps = pd.to_datetime(df[date_col])

        parsed = pd.DataFrame({
            "timestamp_jst": timestamps,
            "price_jpy_mwh": pd.to_numeric(df[price_col], errors="coerce"),
        })

        # Convert JST to UTC (JST = UTC+9)
        parsed["timestamp_utc"] = parsed["timestamp_jst"].dt.tz_localize(
            "Asia/Tokyo"
        ).dt.tz_convert("UTC")
        parsed["market"] = "JEPX"

        frames.append(parsed[["timestamp_utc", "market", "price_jpy_mwh"]])

    if not frames:
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True).dropna(subset=["price_jpy_mwh"])

    # Aggregate 30-min to hourly
    combined = combined.set_index("timestamp_utc")
    hourly = combined.groupby("market").resample("1h")["price_jpy_mwh"].mean().reset_index()

    output_path = OUTPUT_DIR / "jepx_hourly.parquet"
    hourly.to_parquet(output_path, index=False)
    logger.info(f"Saved {len(hourly)} hourly JEPX records")
    return hourly


def _find_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    """Find a column matching one of the candidate names (case-insensitive)."""
    cols_lower = {c.lower().strip(): c for c in df.columns}
    for candidate in candidates:
        if candidate in cols_lower:
            return cols_lower[candidate]
    return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parse_jepx_csvs()
