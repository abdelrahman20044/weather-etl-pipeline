-- Safe to run again. Run after schema.sql.
USE WeatherETL;
GO

-- One row per city per run.
IF OBJECT_ID('dbo.pipeline_run', 'U') IS NULL
CREATE TABLE dbo.pipeline_run (
    run_id INT IDENTITY(1,1) CONSTRAINT PK_pipeline_run PRIMARY KEY,
    city_code VARCHAR(30) NOT NULL,
    start_date DATE NULL,
    end_date DATE NULL,
    status VARCHAR(10) NOT NULL
        CONSTRAINT CK_pipeline_run_status CHECK (status IN ('running', 'success', 'failed')),
    received_count INT NULL,
    inserted_count INT NULL,
    updated_count INT NULL,
    error_message NVARCHAR(4000) NULL,
    started_at_utc DATETIME2(0) NOT NULL
        CONSTRAINT DF_pipeline_run_started DEFAULT SYSUTCDATETIME(),
    finished_at_utc DATETIME2(0) NULL
);
GO

CREATE OR ALTER PROCEDURE dbo.usp_start_pipeline_run
    @city_code VARCHAR(30),
    @start_date DATE,
    @end_date DATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.pipeline_run (city_code, start_date, end_date, status)
    OUTPUT inserted.run_id
    VALUES (@city_code, @start_date, @end_date, 'running');
END;
GO

-- Called outside the upsert transaction, so a rollback cannot remove a failure row.
CREATE OR ALTER PROCEDURE dbo.usp_finish_pipeline_run
    @run_id INT,
    @status VARCHAR(10),
    @received_count INT,
    @inserted_count INT,
    @updated_count INT,
    @error_message NVARCHAR(4000)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.pipeline_run
    SET status = @status,
        received_count = @received_count,
        inserted_count = @inserted_count,
        updated_count = @updated_count,
        error_message = @error_message,
        finished_at_utc = SYSUTCDATETIME()
    WHERE run_id = @run_id;
END;
GO
