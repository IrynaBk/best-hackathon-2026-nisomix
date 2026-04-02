from fastapi import HTTPException
from pymavlink import DFReader

from src.dto.convert_dto import FlightDataResponse, MessageTableResponse, MessageTypesResponse, SensorInfo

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


_SENSOR_PREFIXES = ("GPS", "IMU")

# Fallback human-readable unit labels for well-known Ardupilot unit chars.
# The UNIT log messages define the full mapping; this covers common cases when
# UNIT records are absent from an older log.
_UNIT_CHAR_FALLBACK: dict[str, str] = {
    "s": "s",
    "m": "m",
    "n": "m/s",     # speed (Ardupilot uses 'n' for m/s in UNIT records)
    "z": "m/s/s",   # acceleration
    "r": "rad/s",
    "d": "deg",
    "u": "us",
    "G": "Gauss",
    "h": "hPa",
    "%": "%",
    "-": "",
    "?": "",
}


def _compute_frequency(timestamps_us: list[float]) -> float:
    """Return mean sampling frequency in Hz from a list of microsecond timestamps."""
    if len(timestamps_us) < 2:
        return 0.0
    diffs = [
        timestamps_us[i + 1] - timestamps_us[i]
        for i in range(len(timestamps_us) - 1)
        if timestamps_us[i + 1] > timestamps_us[i]
    ]
    if not diffs:
        return 0.0
    mean_interval_us = sum(diffs) / len(diffs)
    return round(1_000_000.0 / mean_interval_us, 2) if mean_interval_us > 0 else 0.0


def extract_flight_sensor_data(path: str) -> FlightDataResponse:
    """Parse a .BIN log and return structured GPS and IMU sensor data.

    For every GPS* and IMU* message type found in the log the function:
    - Collects all records into a list of dicts (DataFrame-ready).
    - Estimates the sampling frequency from TimeUS deltas.
    - Resolves column unit labels from UNIT / FMTU metadata messages.
    """
    log = DFReader.DFReader_binary(path, zero_time_base=True)

    # --- metadata containers ---
    # UNIT: Id (int, ASCII code of a single char) -> human-readable label
    unit_labels: dict[int, str] = {}
    # FMT: numeric type id -> (message name, ordered column list)
    fmt_info: dict[int, tuple[str, list[str]]] = {}
    # FMTU: numeric type id -> UnitIds string (one char per field)
    fmtu_units: dict[int, str] = {}

    # --- sensor data ---
    sensor_records: dict[str, list[dict]] = {}

    while True:
        msg = log.recv_msg()
        if msg is None:
            break

        t = msg.get_type()

        if t == "UNIT":
            d = msg.to_dict()
            uid = d.get("Id", 0)
            label = d.get("Label", "")
            if isinstance(uid, int):
                unit_labels[uid] = label

        elif t == "FMT":
            d = msg.to_dict()
            type_id = d.get("Type", 0)
            name = str(d.get("Name", "")).strip()
            columns_raw = str(d.get("Columns", ""))
            cols = [c.strip() for c in columns_raw.split(",") if c.strip()]
            if isinstance(type_id, int) and name:
                fmt_info[type_id] = (name, cols)

        elif t == "FMTU":
            d = msg.to_dict()
            fmt_type = d.get("FmtType", 0)
            unit_ids_str = str(d.get("UnitIds", ""))
            if isinstance(fmt_type, int):
                fmtu_units[fmt_type] = unit_ids_str

        elif any(t.startswith(pfx) for pfx in _SENSOR_PREFIXES):
            record = {k: v for k, v in msg.to_dict().items() if k not in _EXCLUDED_KEYS}
            sensor_records.setdefault(t, []).append(record)

    # --- build unit lookup: msg_type -> {column: unit_label} ---
    # Reverse fmt_info to get type_id by name
    name_to_type_id: dict[str, int] = {name: tid for tid, (name, _) in fmt_info.items()}

    def _resolve_units(msg_type: str, columns: list[str]) -> dict[str, str]:
        type_id = name_to_type_id.get(msg_type)
        if type_id is None:
            return {}
        unit_ids_str = fmtu_units.get(type_id, "")
        result: dict[str, str] = {}
        for idx, col in enumerate(columns):
            if idx < len(unit_ids_str):
                char = unit_ids_str[idx]
                char_code = ord(char)
                if char_code in unit_labels:
                    result[col] = unit_labels[char_code]
                else:
                    result[col] = _UNIT_CHAR_FALLBACK.get(char, char)
        return result

    # --- assemble SensorInfo objects ---
    sensors: list[SensorInfo] = []
    for msg_type in sorted(sensor_records.keys()):
        records = sensor_records[msg_type]
        if not records:
            continue

        columns = list(records[0].keys())
        timestamps = [float(r["TimeUS"]) for r in records if "TimeUS" in r]
        freq = _compute_frequency(timestamps)
        units = _resolve_units(msg_type, columns)

        sensors.append(
            SensorInfo(
                message_type=msg_type,
                sampling_frequency_hz=freq,
                columns=columns,
                units=units,
                total_rows=len(records),
                rows=records,
            )
        )

    if not sensors:
        raise HTTPException(
            status_code=404,
            detail="No GPS or IMU messages found in the provided log file.",
        )

    return FlightDataResponse(sensors=sensors)
