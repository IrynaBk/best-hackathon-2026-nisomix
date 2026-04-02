import io
import os
import tempfile
import zipfile

import pandas as pd
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from src.dto.convert_dto import FlightDataResponse, MessageTableResponse, MessageTypesResponse
from src.services.convert_service import extract_flight_sensor_data, parse_bin

router = APIRouter(prefix="/convert", tags=["convert"])


@router.post(
    "/bin",
    summary="Convert ArduPilot .BIN log to table",
    response_model=MessageTypesResponse | MessageTableResponse,
)
async def convert_bin(
    file: UploadFile = File(..., description="ArduPilot dataflash .BIN log file"),
    msg_type: str | None = Query(
        default=None,
        description="Message type to extract (e.g. IMU, ATT, GPS). "
        "Omit to list all available types.",
    ),
) -> MessageTypesResponse | MessageTableResponse:
    if not file.filename or not file.filename.upper().endswith(".BIN"):
        raise HTTPException(status_code=400, detail="Only .BIN files are supported.")

    contents = await file.read()

    with tempfile.NamedTemporaryFile(suffix=".BIN", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        return parse_bin(tmp_path, msg_type)
    finally:
        os.unlink(tmp_path)


def _flight_data_to_zip(data: FlightDataResponse) -> io.BytesIO:
    """Serialize each sensor in *data* as a CSV and pack them into a ZIP archive.

    Column headers are formatted as ``name (unit)`` when a unit is available,
    falling back to the plain column name otherwise.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sensor in data.sensors:
            df = pd.DataFrame(sensor.rows, columns=sensor.columns)

            # Rename columns to include units when available
            rename = {
                col: f"{col} ({sensor.units[col]})" if sensor.units.get(col) else col
                for col in sensor.columns
            }
            df.rename(columns=rename, inplace=True)

            csv_bytes = df.to_csv(index=False).encode()
            zf.writestr(f"{sensor.message_type}.csv", csv_bytes)
    buf.seek(0)
    return buf


@router.post(
    "/flight-data",
    summary="Extract GPS & IMU sensor data from ArduPilot .BIN log",
    response_model=None,
    responses={
        200: {
            "description": "JSON sensor data, or a ZIP archive of CSVs when `include_file=true`.",
            "content": {
                "application/json": {},
                "application/zip": {},
            },
        },
        404: {"description": "No GPS or IMU messages found in the log."},
    },
)
async def extract_flight_data(
    file: UploadFile = File(..., description="ArduPilot dataflash .BIN log file"),
    include_file: bool = Query(
        default=False,
        description="When true, return a ZIP archive containing one CSV per sensor type "
        "(GPS.csv, IMU.csv, …) instead of JSON. "
        "Column headers include the resolved unit in parentheses, e.g. `Alt (m)`.",
    ),
) -> FlightDataResponse | StreamingResponse:
    """Parse a binary Ardupilot flight log and return structured sensor data.

    - Extracts all **GPS\\*** and **IMU\\*** message types.
    - Computes the **sampling frequency** (Hz) for each sensor from `TimeUS` deltas.
    - Resolves **units** for every column from the embedded `UNIT` / `FMTU` metadata.
    - Returns a DataFrame-ready JSON payload, or a ZIP of CSVs when `include_file=true`.
    """
    if not file.filename or not file.filename.upper().endswith(".BIN"):
        raise HTTPException(status_code=400, detail="Only .BIN files are supported.")

    contents = await file.read()

    with tempfile.NamedTemporaryFile(suffix=".BIN", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        data = extract_flight_sensor_data(tmp_path)
    finally:
        os.unlink(tmp_path)

    if not include_file:
        return data

    zip_buf = _flight_data_to_zip(data)
    stem = os.path.splitext(file.filename)[0]
    return StreamingResponse(
        zip_buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{stem}_sensor_data.zip"'},
    )
