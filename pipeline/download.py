"""Download the TLC yellow-taxi trip files and the taxi-zone lookup.

Integrity checks for every file:
  1. The downloaded size matches the server's Content-Length.
  2. A Parquet file opens and its row count is read from its metadata.
  3. A SHA-256 checksum is recorded in data/raw/manifest.json.

Files already present and matching the manifest are not downloaded again,
so re-running the script is cheap. A partial download is written to a
.part file and only renamed once it has passed the checks.

Usage:
    python -m pipeline.download                  # 2025-01 .. 2025-12
    python -m pipeline.download --start 2026-01 --months 1
"""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import requests


PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "yellow_taxi"
REFERENCE_FILE = PROJECT_ROOT / "data" / "reference" / "taxi_zone_lookup.csv"
MANIFEST_FILE = PROJECT_ROOT / "data" / "raw" / "manifest.json"

BASE_URL = os.getenv(
    "FLEETSENSE_TLC_BASE_URL",
    "https://d37ci6vzurychx.cloudfront.net",
)
TRIP_URL = BASE_URL + "/trip-data/yellow_tripdata_{month}.parquet"
ZONE_URL = BASE_URL + "/misc/taxi_zone_lookup.csv"

DEFAULT_START = "2025-01"
DEFAULT_MONTHS = 12

CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 60


def month_range(start: str, months: int) -> list[str]:
    """Return consecutive YYYY-MM strings, e.g. 2025-11, 2025-12, 2026-01."""

    year, month = (int(part) for part in start.split("-"))
    result = []

    for _ in range(months):
        result.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year, month = year + 1, 1

    return result


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parquet_row_count(path: Path) -> int:
    """Open the Parquet footer; raises if the file is truncated or corrupt."""

    with duckdb.connect() as con:
        return con.execute(
            "SELECT SUM(num_rows) FROM parquet_file_metadata(?)",
            [str(path)],
        ).fetchone()[0]


def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    return {}


def save_manifest(manifest: dict) -> None:
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def is_verified(path: Path, entry: dict | None) -> bool:
    """A local file is trusted if its size and checksum match the manifest."""

    return (
        entry is not None
        and path.exists()
        and path.stat().st_size == entry["bytes"]
        and sha256_of(path) == entry["sha256"]
    )


def download(
    url: str, target: Path, session: requests.Session
) -> tuple[int, Path]:
    """Stream url to a .part file next to target; return (bytes, part path)."""

    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")

    with session.get(url, stream=True, timeout=TIMEOUT_SECONDS) as response:
        if response.status_code == 404:
            raise FileNotFoundError(f"Not published yet: {url}")
        response.raise_for_status()

        expected = response.headers.get("Content-Length")
        written = 0

        with partial.open("wb") as handle:
            for chunk in response.iter_content(CHUNK_SIZE):
                handle.write(chunk)
                written += len(chunk)

    if expected is not None and written != int(expected):
        partial.unlink(missing_ok=True)
        raise IOError(
            f"Incomplete download of {url}: "
            f"got {written:,} of {int(expected):,} bytes"
        )

    return written, partial


def fetch(name, url, target, manifest, session, is_parquet):
    entry = manifest.get(name)

    if is_verified(target, entry):
        print(f"  {name}: already verified, skipped")
        return

    if target.exists() and entry is None:
        # File placed by hand before the manifest existed: check it and
        # adopt it instead of downloading it again.
        print(f"  {name}: found locally, verifying...")
        partial = None
    else:
        print(f"  {name}: downloading...")
        _, partial = download(url, target, session)

    check_path = partial or target

    rows = None
    if is_parquet:
        try:
            rows = parquet_row_count(check_path)
        except Exception as error:
            if partial is not None:
                partial.unlink(missing_ok=True)
            raise IOError(f"{name} is not a readable Parquet file") from error

    if partial is not None:
        partial.replace(target)

    manifest[name] = {
        "url": url,
        "bytes": target.stat().st_size,
        "sha256": sha256_of(target),
        "rows": rows,
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save_manifest(manifest)

    detail = f"{rows:,} rows, " if rows is not None else ""
    print(f"  {name}: OK ({detail}{target.stat().st_size:,} bytes)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", default=DEFAULT_START, help="first month, YYYY-MM")
    parser.add_argument("--months", type=int, default=DEFAULT_MONTHS)
    args = parser.parse_args(argv)

    months = month_range(args.start, args.months)
    manifest = load_manifest()

    print("========== FLEETSENSE DATA DOWNLOAD ==========")
    print(f"Months: {months[0]} to {months[-1]} ({len(months)})")

    with requests.Session() as session:
        fetch(
            "taxi_zone_lookup.csv", ZONE_URL, REFERENCE_FILE,
            manifest, session, is_parquet=False,
        )

        for month in months:
            name = f"yellow_tripdata_{month}.parquet"
            fetch(
                name, TRIP_URL.format(month=month), RAW_DIR / name,
                manifest, session, is_parquet=True,
            )

    print("Download and integrity checks completed.")


if __name__ == "__main__":
    main()
