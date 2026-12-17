"""Configuration for the compute-gpu-data collection pipeline."""

import os
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"

# API tokens
ENTSOE_API_TOKEN = os.getenv("ENTSOE_API_TOKEN")
EIA_API_KEY = os.getenv("EIA_API_KEY")

# AWS GPU instance types for spot price collection
INSTANCE_TYPES = [
    "p3.2xlarge",
    "p3.8xlarge",
    "p4d.24xlarge",
    "g5.xlarge",
    "g5.2xlarge",
]

# Approximate launch dates — used to flag unbalanced panel entries
INSTANCE_LAUNCH_DATES = {
    "p3.2xlarge": "2017-10-01",
    "p3.8xlarge": "2017-10-01",
    "p4d.24xlarge": "2020-11-01",
    "g5.xlarge": "2021-11-01",
    "g5.2xlarge": "2021-11-01",
}

# AWS regions to collect
AWS_REGIONS = [
    "us-east-1",
    "us-west-2",
    "eu-west-1",
    "eu-central-1",
    "ap-northeast-1",
    "ap-southeast-1",
]

# Mapping: AWS region -> electricity market identifier
REGION_TO_MARKET = {
    "us-east-1": "PJM",          # Virginia — PJM DOM zone
    "us-west-2": "CAISO",        # Oregon — CAISO NP15
    "eu-west-1": "IE_SEM",       # Ireland — SEM
    "eu-central-1": "DE_LU",     # Frankfurt — Germany/Luxembourg
    "ap-northeast-1": "JEPX",    # Tokyo — JEPX
    "ap-southeast-1": "SGP",     # Singapore — deferred
}

# ENTSO-E bidding zone codes
ENTSOE_ZONES = {
    "IE_SEM": "10Y1001A1001A59C",    # Ireland SEM
    "DE_LU": "10Y1001A1001A82H",     # Germany-Luxembourg
}

# Panel date range
PANEL_START = "2018-01-01"
PANEL_END = datetime.now(timezone.utc).strftime("%Y-%m-%d")  # always "today"
