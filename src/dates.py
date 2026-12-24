from datetime import date, timedelta

from src.config import END_DELAY_DAYS, HISTORY_START_DATE, LOOKBACK_DAYS


def resolve_period(last_loaded, start_date=None, end_date=None, today=None):
    """Return the (start, end) dates to request for one city.

    last_loaded is the city's newest date in SQL Server, or None for a new city.
    start_date and end_date are optional overrides from the command line.
    """
    end = end_date or (today or date.today()) - timedelta(days=END_DELAY_DAYS)

    if start_date is not None:
        start = start_date
    elif last_loaded is None:
        start = date.fromisoformat(HISTORY_START_DATE)
    else:
        start = last_loaded - timedelta(days=LOOKBACK_DAYS)

    if start > end:
        raise ValueError(
            f"Start date {start} is after end date {end}; "
            "pass --start-date to choose an earlier period"
        )
    return start, end
