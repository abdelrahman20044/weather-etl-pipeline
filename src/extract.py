import requests 
from src.config import WEATHER_API_URL, WEATHER_PARAMS
import json
import logging
import ssl
import time

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_WAIT_SECONDS = 2
RATE_LIMIT_WAIT_SECONDS = 60  # Open-Meteo counts requests per minute.

# print(data["daily"].keys())
#print(json.dumps(data, indent=4, ensure_ascii=False)) ##
#daily_data = data["daily"] 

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
   
if __name__ == "__main__":
    raw_json, data = fetch_weather_data(WEATHER_API_URL, WEATHER_PARAMS)
    print(data.keys())   
    print(json.dumps(data, indent=4, ensure_ascii=False))#dict > str
    print(type(raw_json)) #str
    print(type(data))   #dict
    print(raw_json)
    print('\n ...........................')
    print(data)
    
    #python see json as str so we parese int dict to use it
    
    # we send the api body with the file we want to save the body in and then make a folder of the parent path of this file if not exists and if exists we have exist_ok = true and then write the data to the file and then return the file path