import logging
import ssl
import time

import requests

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_WAIT_SECONDS = 2
RATE_LIMIT_WAIT_SECONDS = 60  # Open-Meteo counts requests per minute.

class SystemTrustAdapter(requests.adapters.HTTPAdapter):
    """Also trust the operating system's certificates; verification stays on.

    Antivirus HTTPS scanning (e.g. Avast) re-signs traffic with a certificate
    that Windows trusts but the bundle shipped with requests does not.
    """
    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = ssl.create_default_context()
        super().init_poolmanager(*args, **kwargs)

def fetch_weather_data(url, params):
    with requests.Session() as session:
        session.mount("https://", SystemTrustAdapter())
        response = session.get(url, params=params, timeout=30)
    response.raise_for_status() # Raise HTTPError for 4xx or 5xx
    raw_json = response.text  # Get the response body as decoded JSON text for raw storage.
    data = response.json()  # Parse the JSON response into Python objects; this response becomes a dictionary.  
    return raw_json, data 

def fetch_with_retry(url, params):
    """Call the API, retrying temporary failures up to MAX_RETRIES times."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            return fetch_weather_data(url, params)
        except requests.RequestException as error:
            status = error.response.status_code if error.response is not None else None
            # A 4xx answer (except 429, too many requests) means the request itself is wrong.
            permanent = status is not None and 400 <= status < 500 and status != 429
            if permanent or attempt == MAX_RETRIES:
                raise
            wait = RATE_LIMIT_WAIT_SECONDS if status == 429 else RETRY_WAIT_SECONDS * 2 ** attempt
            logger.warning(
                "API call failed (%s); retry %s of %s in %s seconds",
                error, attempt + 1, MAX_RETRIES, wait,
            )
            time.sleep(wait)
