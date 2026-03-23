"""Log parser: auto-detect format and parse into structured records."""

import json
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Iterator

from .patterns import LogPattern, detect_format, normalize_level, PATTERNS


@dataclass
class LogRecord:
    """A structured log record."""
    line_number: int
    raw: str
    timestamp: Optional[str] = None
    timestamp_parsed: Optional[datetime] = None
    level: Optional[str] = None
    message: str = ""
    source: Optional[str] = None
    trace_id: Optional[str] = None
    request_id: Optional[str] = None
    extra: dict = field(default_factory=dict)
    pattern_name: Optional[str] = None
    file_path: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dict, excluding None values and internal fields."""
        d = asdict(self)
        d.pop("timestamp_parsed", None)
        return {k: v for k, v in d.items() if v is not None}


# Common trace/request ID patterns in log messages
TRACE_PATTERNS = [
    re.compile(r'trace[_-]?id[=:"\s]+([a-f0-9-]{8,})', re.IGNORECASE),
    re.compile(r'x[_-]request[_-]id[=:"\s]+([a-f0-9-]{8,})', re.IGNORECASE),
    re.compile(r'request[_-]?id[=:"\s]+([a-f0-9-]{8,})', re.IGNORECASE),
    re.compile(r'correlation[_-]?id[=:"\s]+([a-f0-9-]{8,})', re.IGNORECASE),
    re.compile(r'\b([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})\b'),
]


def _extract_trace_id(text: str) -> Optional[str]:
    """Try to extract a trace/request ID from text."""
    for pattern in TRACE_PATTERNS:
        m = pattern.search(text)
        if m:
            return m.group(1)
    return None


def _parse_timestamp(ts_str: str, fmt: Optional[str] = None) -> Optional[datetime]:
    """Try to parse a timestamp string."""
    if not ts_str:
        return None

    # Try explicit format first
    if fmt:
        try:
            return datetime.strptime(ts_str, fmt)
        except (ValueError, TypeError):
            pass

    # Try common formats
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S,%f",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%d/%b/%Y:%H:%M:%S %z",
        "%Y/%m/%d %H:%M:%S",
    ]

    for f in formats:
        try:
            return datetime.strptime(ts_str, f)
        except (ValueError, TypeError):
            continue

    return None


def _parse_json_line(line: str, line_number: int) -> Optional[LogRecord]:
    """Parse a JSON log line."""
    try:
        data = json.loads(line)
    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(data, dict):
        return None

    # Extract common fields
    timestamp = (
        data.get("timestamp")
        or data.get("time")
        or data.get("@timestamp")
        or data.get("ts")
        or data.get("datetime")
    )

    level = (
        data.get("level")
        or data.get("severity")
        or data.get("loglevel")
        or data.get("log_level")
    )

    message = (
        data.get("message")
        or data.get("msg")
        or data.get("log")
        or data.get("text")
        or ""
    )

    source = (
        data.get("source")
        or data.get("logger")
        or data.get("module")
        or data.get("service")
        or data.get("app")
    )

    trace_id = (
        data.get("trace_id")
        or data.get("traceId")
        or data.get("x-request-id")
        or data.get("request_id")
        or data.get("correlation_id")
    )

    # Remaining fields go to extra
    known_keys = {
        "timestamp", "time", "@timestamp", "ts", "datetime",
        "level", "severity", "loglevel", "log_level",
        "message", "msg", "log", "text",
        "source", "logger", "module", "service", "app",
        "trace_id", "traceId", "x-request-id", "request_id", "correlation_id",
    }
    extra = {k: v for k, v in data.items() if k not in known_keys}

    timestamp_str = str(timestamp) if timestamp else None
    timestamp_parsed = _parse_timestamp(timestamp_str) if timestamp_str else None

    if not trace_id and message:
        trace_id = _extract_trace_id(str(message))

    return LogRecord(
        line_number=line_number,
        raw=line,
        timestamp=timestamp_str,
        timestamp_parsed=timestamp_parsed,
        level=normalize_level(str(level)) if level else None,
        message=str(message),
        source=str(source) if source else None,
        trace_id=str(trace_id) if trace_id else None,
        extra=extra,
        pattern_name="json",
    )


def _parse_with_pattern(
    line: str, line_number: int, pattern: LogPattern
) -> LogRecord:
    """Parse a line using a specific pattern."""
    match = pattern.regex.match(line)

    if not match:
        return LogRecord(
            line_number=line_number,
            raw=line,
            message=line,
            pattern_name="bare",
        )

    groups = match.groupdict()

    timestamp = groups.get("timestamp")
    timestamp_parsed = _parse_timestamp(timestamp, pattern.timestamp_format)

    level = normalize_level(groups.get("level") or groups.get("severity"))

    message = groups.get("message", "")

    source = (
        groups.get("logger")
        or groups.get("program")
        or groups.get("app_name")
        or groups.get("source")
        or groups.get("component")
        or groups.get("hostname")
    )

    trace_id = groups.get("request_id") or groups.get("trace_id")
    if not trace_id:
        # Try to find in message
        full_text = line
        trace_id = _extract_trace_id(full_text)

    # Gather extra fields
    known = {
        "timestamp", "level", "severity", "message",
        "logger", "program", "app_name", "source", "component", "hostname",
        "request_id", "trace_id",
    }
    extra = {k: v for k, v in groups.items() if k not in known and v is not None}

    return LogRecord(
        line_number=line_number,
        raw=line,
        timestamp=timestamp,
        timestamp_parsed=timestamp_parsed,
        level=level,
        message=message,
        source=source,
        trace_id=trace_id,
        extra=extra,
        pattern_name=pattern.name,
    )


def parse_file(
    file_path: str,
    pattern: Optional[LogPattern] = None,
    max_lines: Optional[int] = None,
) -> list[LogRecord]:
    """Parse a log file into structured records.

    Args:
        file_path: Path to the log file.
        pattern: Force a specific pattern (auto-detect if None).
        max_lines: Maximum lines to parse (None = all).

    Returns:
        List of LogRecord objects.
    """
    with open(file_path, "r", errors="replace") as f:
        lines = f.readlines()

    if not lines:
        return []

    # Auto-detect format if not specified
    if pattern is None:
        pattern = detect_format(lines)

    records = []
    for i, line in enumerate(lines, 1):
        if max_lines and i > max_lines:
            break

        stripped = line.rstrip("\n\r")
        if not stripped:
            continue

        if pattern.name == "json":
            record = _parse_json_line(stripped, i)
            if record is None:
                record = LogRecord(
                    line_number=i, raw=stripped, message=stripped, pattern_name="bare"
                )
        else:
            record = _parse_with_pattern(stripped, i, pattern)

        record.file_path = file_path
        records.append(record)

    return records


def parse_lines(
    lines: list[str],
    pattern: Optional[LogPattern] = None,
) -> list[LogRecord]:
    """Parse a list of log lines into structured records."""
    if not lines:
        return []

    if pattern is None:
        pattern = detect_format(lines)

    records = []
    for i, line in enumerate(lines, 1):
        stripped = line.rstrip("\n\r")
        if not stripped:
            continue

        if pattern.name == "json":
            record = _parse_json_line(stripped, i)
            if record is None:
                record = LogRecord(
                    line_number=i, raw=stripped, message=stripped, pattern_name="bare"
                )
        else:
            record = _parse_with_pattern(stripped, i, pattern)

        records.append(record)

    return records


def stream_file(
    file_path: str,
    pattern: Optional[LogPattern] = None,
) -> Iterator[LogRecord]:
    """Stream-parse a log file yielding records one at a time (memory-efficient)."""
    # Read a sample for format detection
    if pattern is None:
        with open(file_path, "r", errors="replace") as f:
            sample = [f.readline() for _ in range(20)]
        pattern = detect_format(sample)

    with open(file_path, "r", errors="replace") as f:
        for i, line in enumerate(f, 1):
            stripped = line.rstrip("\n\r")
            if not stripped:
                continue

            if pattern.name == "json":
                record = _parse_json_line(stripped, i)
                if record is None:
                    record = LogRecord(
                        line_number=i, raw=stripped, message=stripped, pattern_name="bare"
                    )
            else:
                record = _parse_with_pattern(stripped, i, pattern)

            record.file_path = file_path
            yield record
