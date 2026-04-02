from fastapi import HTTPException
from pymavlink import DFReader

from src.dto.convert_dto import MessageTableResponse, MessageTypesResponse

_EXCLUDED_KEYS = {"mavpackettype"}
_META_TYPES = frozenset({"FMT", "FMTU", "UNIT", "MULT"})


def list_message_types(path: str) -> MessageTypesResponse:
    """Return all non-meta message types present in the log."""
    log = DFReader.DFReader_binary(path, zero_time_base=True)
    types: set[str] = set()

    while True:
        msg = log.recv_msg()
        if msg is None:
            break
        t = msg.get_type()
        if t not in _META_TYPES:
            types.add(t)

    return MessageTypesResponse(available_message_types=sorted(types))


def extract_message_table(path: str, msg_type: str) -> MessageTableResponse:
    """Extract all records of a given message type as a table."""
    target = msg_type.upper()
    log = DFReader.DFReader_binary(path, zero_time_base=True)
    columns: list[str] = []
    rows: list[dict] = []

    while True:
        msg = log.recv_msg()
        if msg is None:
            break
        if msg.get_type() != target:
            continue

        record = {k: v for k, v in msg.to_dict().items() if k not in _EXCLUDED_KEYS}

        if not columns:
            columns = list(record.keys())

        rows.append(record)

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"Message type '{target}' not found in log. "
            "Call without msg_type to list available types.",
        )

    return MessageTableResponse(
        message_type=target,
        columns=columns,
        total_rows=len(rows),
        rows=rows,
    )


def parse_bin(
    path: str, msg_type: str | None
) -> MessageTypesResponse | MessageTableResponse:
    if msg_type is None:
        return list_message_types(path)
    return extract_message_table(path, msg_type)
