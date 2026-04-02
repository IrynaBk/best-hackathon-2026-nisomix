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
