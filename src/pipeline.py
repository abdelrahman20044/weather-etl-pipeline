import os
import argparse
import json
import logging
import re
from pathlib import Path
from datetime import date, datetime, timezone
from dotenv import load_dotenv

from src.config import CITIES, WEATHER_API_URL, WEATHER_PARAMS
from src.dates import resolve_period
from src.extract import fetch_with_retry
from src.raw_storage import save_raw_json, read_raw_json
from src.transform import transform_weather_data
from src.load import (
    get_last_loaded_dates, load_weather_records, logged_run, run_quality_check)

logger = logging.getLogger(__name__)
project_root = Path(__file__).resolve().parent.parent

# Files saved by the pipeline: <city>_<start>_<end>_<timestamp>.json
RAW_FILE_NAME = re.compile(r"(?P<city>.+)_(?P<start>\d{4}-\d\d-\d\d)_(?P<end>\d{4}-\d\d-\d\d)_\w+\.json")

def get_connection_string():
    load_dotenv(project_root / ".env")
    connection_string = os.getenv("WEATHER_DB_CONNECTION")
    if not connection_string or not connection_string.strip():
        raise ValueError("WEATHER_DB_CONNECTION is required")
    return connection_string

def extract_city(city, start, end):
    """Request one city, save the raw response, and return the parsed data."""
    params = {
        **WEATHER_PARAMS,
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "start_date": start,
        "end_date": end,
    }
    raw_json, data = fetch_with_retry(WEATHER_API_URL, params)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    filename = f"{city['code']}_{start}_{end}_{timestamp}.json"
    saved_path = save_raw_json(raw_json, project_root / "data" / "raw" / filename)
    logger.info("Raw response saved: %s", saved_path)
    return data

def run_city(city, last_loaded, connection_string, start_date=None, end_date=None):
    code = city["code"]
    try:
        start, end = resolve_period(last_loaded, start_date, end_date)
    except ValueError:
        with logged_run(connection_string, code, start_date, end_date):
            raise
    start, end = start.isoformat(), end.isoformat()
    logger.info("City started: city=%s, last_loaded=%s, start=%s, end=%s",
                code, last_loaded, start, end)
    with logged_run(connection_string, code, start, end) as run:
        data = extract_city(city, start, end)
        records = transform_weather_data(data, code, start, end)
        run["received"] = len(records)
        run.update(load_weather_records(records, connection_string))
    return run

def run_all_cities(start_date=None, end_date=None):
    """Run every configured city. Return (results, failed city codes)."""
    connection_string = get_connection_string()
    last_dates = get_last_loaded_dates(connection_string)
    results = {}
    failed = []
    for city in CITIES:
        code = city["code"]
        try:
            results[code] = run_city(
                city, last_dates.get(code), connection_string, start_date, end_date)
        except Exception:
            # One bad city must not stop the others.
            logger.exception("City failed: city=%s", code)
            failed.append(code)

    for code, result in results.items():
        logger.info("Summary: city=%s, received=%s, inserted=%s, updated=%s",
                    code, result["received"], result["inserted"], result["updated"])
    logger.info("Pipeline finished: succeeded=%s, failed=%s %s",
                len(results), len(failed), failed)
    run_quality_check(connection_string)
    return results, failed

def run_raw_file(raw_file, start_date=None, end_date=None):
    """Load a saved response without calling the API.

    City and dates come from the pipeline's own file names. Any other name is
    treated as Cairo with the WEATHER_PARAMS dates.
    """
    raw_file = Path(raw_file)
    match = RAW_FILE_NAME.fullmatch(raw_file.name)
    if match:
        city_code, file_start, file_end = match["city"], match["start"], match["end"]
        if city_code not in {city["code"] for city in CITIES}:
            raise ValueError(f"Unknown city in file name: {city_code}")
    else:
        city_code = "cairo"
        file_start, file_end = WEATHER_PARAMS["start_date"], WEATHER_PARAMS["end_date"]
    start = start_date.isoformat() if start_date else file_start
    end = end_date.isoformat() if end_date else file_end

    logger.info("Replay started: city=%s, start=%s, end=%s, file=%s",
                city_code, start, end, raw_file.resolve())
    connection_string = get_connection_string()
    with logged_run(connection_string, city_code, start, end) as result:
        data = json.loads(read_raw_json(raw_file))
        records = transform_weather_data(data, city_code, start, end)
        result["received"] = len(records)
        result.update(load_weather_records(records, connection_string))
    logger.info("Replay completed: received=%s, inserted=%s, updated=%s",
                result["received"], result["inserted"], result["updated"])
    return result

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the weather ETL pipeline.")
    parser.add_argument(
        "--raw-file",
        type=Path,
        help="Load a saved JSON response instead of requesting the API.",
    )
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        help="First date, YYYY-MM-DD. Default: 2021-01-01 for a new city, "
             "or 7 days before the last loaded date.",
    )
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        help="Last date, YYYY-MM-DD. Default: today minus 7 days.",
    )
    args = parser.parse_args(argv)
    if args.start_date and args.end_date and args.start_date > args.end_date:
        parser.error("--start-date must not be after --end-date")
    return args

def configure_logging():
    log_file = project_root / "logs" / "pipeline.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )

if __name__ == "__main__":
    args = parse_args()
    configure_logging()
    try:
        if args.raw_file is not None:
            run_raw_file(args.raw_file, args.start_date, args.end_date)
            failed = []
        else:
            _, failed = run_all_cities(args.start_date, args.end_date)
    except Exception:
        logger.exception("Pipeline failed")
        raise SystemExit(1)
    if failed:
        raise SystemExit(1)
