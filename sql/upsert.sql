-- Safe to run again. Run after schema.sql.
USE WeatherETL;
GO

-- Moves stg.daily_weather into dbo.daily_weather and returns both row counts.
CREATE OR ALTER PROCEDURE dbo.usp_upsert_daily_weather
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @inserted INT, @updated INT;

    BEGIN TRY
        BEGIN TRANSACTION;

        -- Update only rows where at least one value changed.
        UPDATE target
        SET temperature_max_c = source.temperature_max_c,
            temperature_min_c = source.temperature_min_c,
            precipitation_mm = source.precipitation_mm
        FROM dbo.daily_weather AS target
        JOIN stg.daily_weather AS source
            ON source.city_code = target.city_code
           AND source.weather_date = target.weather_date
        WHERE source.temperature_max_c <> target.temperature_max_c
           OR source.temperature_min_c <> target.temperature_min_c
           OR source.precipitation_mm <> target.precipitation_mm;

        SET @updated = @@ROWCOUNT;

        INSERT INTO dbo.daily_weather
            (city_code, weather_date, temperature_max_c, temperature_min_c, precipitation_mm)
        SELECT source.city_code, source.weather_date, source.temperature_max_c,
               source.temperature_min_c, source.precipitation_mm
        FROM stg.daily_weather AS source
        WHERE NOT EXISTS (
            SELECT 1
            FROM dbo.daily_weather AS target
            WHERE target.city_code = source.city_code
              AND target.weather_date = source.weather_date
        );

        SET @inserted = @@ROWCOUNT;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH;

    SELECT @inserted AS inserted, @updated AS updated;
END;
GO
