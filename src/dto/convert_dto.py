from typing import Any

from pydantic import BaseModel, Field




class MessageTypesResponse(BaseModel):
    available_message_types: list[str] = Field(
        description="Sorted list of all message types present in the log."
    )

    model_config = {"json_schema_extra": {"example": {"available_message_types": ["ATT", "GPS", "IMU"]}}}


class MessageTableResponse(BaseModel):
    message_type: str = Field(description="The extracted message type (uppercased).")
    columns: list[str] = Field(description="Ordered column names for each row.")
    total_rows: int = Field(description="Total number of records extracted.")
    rows: list[dict[str, Any]] = Field(description="Table rows as key-value records.")

    model_config = {
        "json_schema_extra": {
            "example": {
                "message_type": "ATT",
                "columns": ["TimeUS", "DesRoll", "Roll", "DesPitch", "Pitch", "DesYaw", "Yaw", "AEKF"],
                "total_rows": 2627,
                "rows": [
                    {
                        "TimeUS": 50654626,
                        "DesRoll": 1.51,
                        "Roll": 1.51,
                        "DesPitch": 70.11,
                        "Pitch": 70.12,
                        "DesYaw": 0.0,
                        "Yaw": 359.9,
                        "AEKF": 0,
                    }
                ],
            }
        }
    }


class SensorInfo(BaseModel):
    message_type: str = Field(description="Sensor message type, e.g. 'GPS', 'IMU', 'IMU2'.")
    sampling_frequency_hz: float = Field(description="Estimated sampling frequency in Hz derived from TimeUS deltas.")
    columns: list[str] = Field(description="Ordered column names.")
    units: dict[str, str] = Field(description="Mapping of column name to unit string (e.g. 'm', 'm/s', 'deg'). Empty string when unit is unknown.")
    total_rows: int = Field(description="Total number of records extracted for this sensor.")
    rows: list[dict[str, Any]] = Field(description="All records as key-value dicts.")

    model_config = {
        "json_schema_extra": {
            "example": {
                "message_type": "GPS",
                "sampling_frequency_hz": 5.0,
                "columns": ["TimeUS", "Status", "GMS", "GWk", "NSats", "HDop", "Lat", "Lng", "Alt", "Spd", "GCrs", "VZ", "Yaw", "U"],
                "units": {"TimeUS": "us", "Lat": "deg", "Lng": "deg", "Alt": "m", "Spd": "m/s", "GCrs": "deg", "VZ": "m/s"},
                "total_rows": 1200,
                "rows": [{"TimeUS": 50654626, "Lat": 50.45, "Lng": 30.52, "Alt": 120.5}],
            }
        }
    }


class FlightDataResponse(BaseModel):
    sensors: list[SensorInfo] = Field(
        description="Structured sensor data extracted from the log. "
        "Contains one entry per detected GPS* and IMU* message type."
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "sensors": [
                    {
                        "message_type": "GPS",
                        "sampling_frequency_hz": 5.0,
                        "columns": ["TimeUS", "Lat", "Lng", "Alt"],
                        "units": {"TimeUS": "us", "Lat": "deg", "Lng": "deg", "Alt": "m"},
                        "total_rows": 1200,
                        "rows": [{"TimeUS": 50654626, "Lat": 50.45, "Lng": 30.52, "Alt": 120.5}],
                    },
                    {
                        "message_type": "IMU",
                        "sampling_frequency_hz": 400.0,
                        "columns": ["TimeUS", "GyrX", "GyrY", "GyrZ", "AccX", "AccY", "AccZ"],
                        "units": {"TimeUS": "us", "GyrX": "rad/s", "GyrY": "rad/s", "GyrZ": "rad/s", "AccX": "m/s/s", "AccY": "m/s/s", "AccZ": "m/s/s"},
                        "total_rows": 96000,
                        "rows": [{"TimeUS": 50654626, "GyrX": 0.001, "GyrY": -0.002, "GyrZ": 0.0, "AccX": 0.1, "AccY": -0.05, "AccZ": 9.81}],
                    },
                ]
            }
        }
    }
