WEATHER_API_URL = 'https://archive-api.open-meteo.com/v1/archive'
# Shared request settings. The Cairo coordinates and January dates are the defaults
# for --raw-file replay; API runs replace them for each city.
WEATHER_PARAMS =  {
          'latitude':30.0444,
          'longitude':31.2357,
          'start_date':'2026-01-01',
          'end_date':'2026-01-31',
          'daily':'temperature_2m_max,temperature_2m_min,precipitation_sum',
          'models':'era5',
          'timezone':'Africa/Cairo', }

# Date rules for API runs.
HISTORY_START_DATE = '2021-01-01'  # First day requested for a city with no rows yet.
LOOKBACK_DAYS = 7                  # Loaded cities re-read this many days before their last date.
END_DELAY_DAYS = 7                 # Recent ERA5 days are not published yet, so stop here.

# Each city is in a different ERA5 grid cell. Giza is left out because it shares
# Cairo's cell and would return exactly the same numbers.
CITIES = [
    {'code': 'cairo', 'name': 'Cairo', 'region': 'Greater Cairo', 'latitude': 30.0444, 'longitude': 31.2357},
    {'code': 'alexandria', 'name': 'Alexandria', 'region': 'Mediterranean Coast', 'latitude': 31.2001, 'longitude': 29.9187},
    {'code': 'marsa_matruh', 'name': 'Marsa Matruh', 'region': 'Mediterranean Coast', 'latitude': 31.3543, 'longitude': 27.2373},
    {'code': 'port_said', 'name': 'Port Said', 'region': 'Suez Canal', 'latitude': 31.2653, 'longitude': 32.3019},
    {'code': 'suez', 'name': 'Suez', 'region': 'Suez Canal', 'latitude': 29.9668, 'longitude': 32.5498},
    {'code': 'asyut', 'name': 'Asyut', 'region': 'Upper Egypt', 'latitude': 27.1809, 'longitude': 31.1837},
    {'code': 'luxor', 'name': 'Luxor', 'region': 'Upper Egypt', 'latitude': 25.6872, 'longitude': 32.6396},
    {'code': 'aswan', 'name': 'Aswan', 'region': 'Upper Egypt', 'latitude': 24.0889, 'longitude': 32.8998},
    {'code': 'hurghada', 'name': 'Hurghada', 'region': 'Red Sea and Sinai', 'latitude': 27.2579, 'longitude': 33.8116},
    {'code': 'sharm_el_sheikh', 'name': 'Sharm El Sheikh', 'region': 'Red Sea and Sinai', 'latitude': 27.9158, 'longitude': 34.3300},
]
