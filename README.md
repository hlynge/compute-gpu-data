# Compute GPU Data

Daily prices for cloud GPU compute, collected alongside the electricity and gas
prices of the regions where the GPUs run. Built to test whether the cost of
energy shows up in the price of GPU compute.

The analysis lives in a companion repository, `hlynge/compute-gpu-analysis`,
which is private for now.

## Sources

| Group | Source | Collector |
|---|---|---|
| GPU prices | AWS EC2 spot (p3, p4d, g5 instances) | `src/collectors/aws_spot.py` |
| | Azure spot, Google Cloud spot | `azure_spot.py`, `gcp_spot.py` |
| | RunPod, Vast.ai (GPU marketplaces) | `runpod.py`, `vastai.py` |
| Electricity | CAISO (California), PJM, ENTSO-E (Europe), JEPX (Japan), Ember | `caiso.py`, `pjm.py`, `entsoe.py`, `jepx.py`, `ember.py` |
| Gas | Henry Hub (EIA), Dutch TTF | `eia.py`, `collect_daily.py` |
| Controls | Temperature at data-centre locations (Open-Meteo) | `collect_daily.py` |

Historical AWS spot prices for 2022–2024 come from a public Zenodo archive
(`zenodo_spot.py`).

## How it runs

A GitHub Actions workflow (`.github/workflows/daily_collect.yml`) runs
`src/collect_daily.py` every morning and commits the day's snapshots to
`data/raw/`. API keys are stored as repository secrets.

`src/merge.py` combines everything into an analysis panel at the
region × instance type × hour level (`data/processed/panel.parquet`, plus daily,
weekly and monthly versions). The processed panel and the large historical
backfill files are not tracked in git; rebuild them with:

```bash
uv sync
uv run python -m src.merge
```

## Coverage notes

- Daily collection started on 13 April 2026.
- **AWS spot prices stop on 10 October 2026**, when the AWS account used for
  collection closed. The other GPU sources continue.

## License

Data: [CC BY 4.0](LICENSE) · Code: [MIT](LICENSE-CODE).
Prices and energy data come from the providers named above; please credit them
as the original sources.
