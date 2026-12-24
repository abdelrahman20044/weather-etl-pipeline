-- Safe to run again: each object is created only when it is missing.
IF DB_ID('WeatherETL') IS NULL
    CREATE DATABASE WeatherETL;
GO
USE WeatherETL;
GO

IF OBJECT_ID('dbo.daily_weather', 'U') IS NULL
CREATE TABLE dbo.daily_weather (
    city_code VARCHAR(30) NOT NULL,
    weather_date DATE NOT NULL,
    temperature_max_c DECIMAL(5,2) NOT NULL,
    temperature_min_c DECIMAL(5,2) NOT NULL,
    precipitation_mm DECIMAL(8,2) NOT NULL,
    CONSTRAINT PK_daily_weather PRIMARY KEY (city_code, weather_date),
    CONSTRAINT CK_daily_weather_temperature CHECK (temperature_min_c <= temperature_max_c),
    CONSTRAINT CK_daily_weather_precipitation CHECK (precipitation_mm >= 0)
);
GO

IF SCHEMA_ID('stg') IS NULL
    EXEC('CREATE SCHEMA stg');
GO

-- Holds one city at a time. Same types as the final table, so values compare exactly.
IF OBJECT_ID('stg.daily_weather', 'U') IS NULL
CREATE TABLE stg.daily_weather (
    city_code VARCHAR(30) NOT NULL,
    weather_date DATE NOT NULL,
    temperature_max_c DECIMAL(5,2) NOT NULL,
    temperature_min_c DECIMAL(5,2) NOT NULL,
    precipitation_mm DECIMAL(8,2) NOT NULL
);
GO
