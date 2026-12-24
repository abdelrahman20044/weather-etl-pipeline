-- Safe to run again. Run after schema.sql.
USE WeatherETL;
GO

-- Returns one row per check, then raises an error if any check found a problem.
CREATE OR ALTER PROCEDURE dbo.usp_check_daily_weather
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @checks TABLE (check_name VARCHAR(30), problem_count INT);
    DECLARE @first_date DATE, @last_date DATE;

    SELECT @first_date = MIN(weather_date), @last_date = MAX(weather_date)
    FROM dbo.daily_weather;

    IF @first_date IS NULL
        THROW 50001, 'Quality check failed: dbo.daily_weather is empty.', 1;

    INSERT INTO @checks
    SELECT 'duplicates', COUNT(*)
    FROM (
        SELECT city_code, weather_date
        FROM dbo.daily_weather
        GROUP BY city_code, weather_date
        HAVING COUNT(*) > 1
    ) AS duplicate_keys;

    INSERT INTO @checks
    SELECT 'nulls', COUNT(*)
    FROM dbo.daily_weather
    WHERE city_code IS NULL
       OR weather_date IS NULL
       OR temperature_max_c IS NULL
       OR temperature_min_c IS NULL
       OR precipitation_mm IS NULL;

    INSERT INTO @checks
    SELECT 'min_above_max', COUNT(*)
    FROM dbo.daily_weather
    WHERE temperature_min_c > temperature_max_c;

    -- Every city must cover the full range found in the table,
    -- so a city that starts late or stops early is also reported.
    INSERT INTO @checks
    SELECT 'missing_days', ISNULL(SUM(missing_days), 0)
    FROM (
        SELECT DATEDIFF(DAY, @first_date, @last_date) + 1
               - COUNT(DISTINCT weather_date) AS missing_days
        FROM dbo.daily_weather
        GROUP BY city_code
    ) AS city_days;

    SELECT check_name, problem_count,
           CASE WHEN problem_count = 0 THEN 'pass' ELSE 'fail' END AS result
    FROM @checks;

    DECLARE @message NVARCHAR(2000);
    SELECT @message = STRING_AGG(CONCAT(check_name, '=', problem_count), ', ')
    FROM @checks
    WHERE problem_count > 0;

    IF @message IS NOT NULL
    BEGIN
        SET @message = CONCAT('Quality check failed: ', @message);
        THROW 50002, @message, 1;
    END;
END;
GO
