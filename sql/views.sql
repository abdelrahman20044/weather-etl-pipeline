-- Safe to run again. Run after schema.sql.
USE WeatherETL;
GO

-- days_count shows when a month is incomplete.
CREATE OR ALTER VIEW dbo.vw_monthly_weather
AS
SELECT city_code,
       DATEFROMPARTS(YEAR(weather_date), MONTH(weather_date), 1) AS month_start,
       COUNT(*) AS days_count,
       CAST(AVG(temperature_max_c) AS DECIMAL(5,2)) AS avg_max_c,
       CAST(AVG(temperature_min_c) AS DECIMAL(5,2)) AS avg_min_c,
       CAST(AVG(precipitation_mm) AS DECIMAL(8,2)) AS avg_daily_precipitation_mm,
       SUM(precipitation_mm) AS total_precipitation_mm
FROM dbo.daily_weather
GROUP BY city_code, DATEFROMPARTS(YEAR(weather_date), MONTH(weather_date), 1);
GO

-- Rank 1 is the hottest city of the month, by average daily maximum.
CREATE OR ALTER VIEW dbo.vw_monthly_city_ranking
AS
SELECT month_start, city_code, avg_max_c,
       RANK() OVER (PARTITION BY month_start ORDER BY avg_max_c DESC) AS heat_rank
FROM dbo.vw_monthly_weather;
GO

-- The average is NULL until a city has 7 days. The quality check
-- guarantees there are no gaps, so 7 rows always mean 7 days.
CREATE OR ALTER VIEW dbo.vw_rolling_7_day_average
AS
SELECT city_code, weather_date, temperature_max_c,
       CASE WHEN COUNT(*) OVER last_7 = 7
            THEN CAST(AVG(temperature_max_c) OVER last_7 AS DECIMAL(5,2)) END AS avg_max_7d_c,
       CASE WHEN COUNT(*) OVER last_7 = 7
            THEN CAST(AVG(temperature_min_c) OVER last_7 AS DECIMAL(5,2)) END AS avg_min_7d_c
FROM dbo.daily_weather
WINDOW last_7 AS (PARTITION BY city_code ORDER BY weather_date
                  ROWS BETWEEN 6 PRECEDING AND CURRENT ROW);
GO
