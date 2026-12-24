import logging
from contextlib import contextmanager

import pyodbc

logger = logging.getLogger(__name__)

def get_last_loaded_dates(connection_string):
    """Return {city_code: newest weather_date} for every city already in the table."""
    connection = pyodbc.connect(connection_string, timeout=10)
    try:
        rows = connection.cursor().execute(
            "SELECT city_code, MAX(weather_date) FROM dbo.daily_weather GROUP BY city_code;"
        ).fetchall()
        return {city_code: last_date for city_code, last_date in rows}
    finally:
        connection.close()

def stage_records(records, connection_string):
    """Clear stg.daily_weather, then fill it with one city's records."""
    # autocommit: the stored procedure manages its own transaction.
    connection = pyodbc.connect(connection_string, timeout=10, autocommit=True)
    try:
        cursor = connection.cursor()
        cursor.execute("TRUNCATE TABLE stg.daily_weather;")
        cursor.fast_executemany = True
        cursor.executemany(
            """INSERT INTO stg.daily_weather
               (city_code, weather_date, temperature_max_c, temperature_min_c, precipitation_mm)
               VALUES (?, ?, ?, ?, ?);""",
            [(r["city_code"], r["weather_date"], r["temperature_max_c"],
              r["temperature_min_c"], r["precipitation_mm"]) for r in records],
        )
    finally:
        connection.close()

def upsert_staged(connection_string):
    """Run the upsert procedure and return its inserted and updated counts."""
    connection = pyodbc.connect(connection_string, timeout=10, autocommit=True)
    try:
        row = connection.cursor().execute("EXEC dbo.usp_upsert_daily_weather;").fetchone()
        return {"inserted": row.inserted, "updated": row.updated}
    finally:
        connection.close()

def load_weather_records(records, connection_string):
    stage_records(records, connection_string)
    result = {"received": len(records), **upsert_staged(connection_string)}
    logger.info("Loading completed: received=%s, inserted=%s, updated=%s",
                result["received"], result["inserted"], result["updated"])
    return result

def call_procedure(connection_string, sql, *params):
    """Run one procedure in its own connection and return its first row, if any."""
    connection = pyodbc.connect(connection_string, timeout=10, autocommit=True)
    try:
        cursor = connection.cursor().execute(sql, *params)
        return cursor.fetchone() if cursor.description else None
    finally:
        connection.close()

@contextmanager
def logged_run(connection_string, city_code, start_date, end_date):
    """Record one city load in dbo.pipeline_run, whether it succeeds or fails.

    The caller puts received, inserted and updated in the yielded dictionary.
    """
    run_id = call_procedure(
        connection_string, "EXEC dbo.usp_start_pipeline_run ?, ?, ?;",
        city_code, start_date, end_date).run_id
    counts = {}

    def finish(status, error=None):
        call_procedure(
            connection_string, "EXEC dbo.usp_finish_pipeline_run ?, ?, ?, ?, ?, ?;",
            run_id, status, counts.get("received"), counts.get("inserted"),
            counts.get("updated"), error)

    try:
        yield counts
    except Exception as error:
        try:
            finish("failed", f"{type(error).__name__}: {error}"[:4000])
        except pyodbc.Error:
            logger.exception("Could not record the failure of run_id=%s", run_id)
        raise
    finish("success")

def run_quality_check(connection_string):
    """Run the quality check procedure; raises pyodbc.Error if a check fails."""
    connection = pyodbc.connect(connection_string, timeout=10, autocommit=True)
    try:
        cursor = connection.cursor().execute("EXEC dbo.usp_check_daily_weather;")
        for row in cursor.fetchall():
            logger.info("Quality check: %s=%s (%s)", row.check_name, row.problem_count, row.result)
        cursor.nextset()  # The procedure's error arrives after its result rows.
    finally:
        connection.close()
