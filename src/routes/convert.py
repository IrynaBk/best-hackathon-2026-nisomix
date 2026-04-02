import os
import tempfile

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from src.dto.convert_dto import MessageTableResponse, MessageTypesResponse
from src.services.convert_service import parse_bin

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
