"""Correlate logs: match records across files by trace_id, request_id, or timestamp proximity."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Optional

from .parser import LogRecord, parse_file


@dataclass
class CorrelationGroup:
    """A group of correlated log records."""
    correlation_key: str
    correlation_type: str  # "trace_id", "request_id", "timestamp"
    records: list[LogRecord] = field(default_factory=list)
    files: set = field(default_factory=set)
    time_span_ms: Optional[float] = None

    def add(self, record: LogRecord) -> None:
        self.records.append(record)
        if record.file_path:
            self.files.add(record.file_path)

    def compute_time_span(self) -> Optional[float]:
        """Compute time span in ms between first and last record."""
        timestamps = [
            r.timestamp_parsed for r in self.records if r.timestamp_parsed
        ]
        if len(timestamps) < 2:
            return None
        timestamps.sort()
        delta = timestamps[-1] - timestamps[0]
        self.time_span_ms = delta.total_seconds() * 1000
        return self.time_span_ms


@dataclass
class CorrelationResult:
    """Result of a correlation analysis."""
    groups: list[CorrelationGroup]
    total_records: int
    correlated_records: int
    uncorrelated_records: int
    files_analyzed: list[str]

    @property
    def correlation_rate(self) -> float:
        if self.total_records == 0:
            return 0.0
        return self.correlated_records / self.total_records


def correlate_by_trace_id(records_by_file: dict[str, list[LogRecord]]) -> list[CorrelationGroup]:
    """Correlate records across files by trace_id or request_id.

    Args:
        records_by_file: Dict mapping file paths to their parsed records.

    Returns:
        List of CorrelationGroup objects, sorted by earliest timestamp.
    """
    groups = {}  # key -> CorrelationGroup

    for file_path, records in records_by_file.items():
        for record in records:
            key = record.trace_id or record.request_id
            if not key:
                # Check extra fields
                key = record.extra.get("trace_id") or record.extra.get("request_id")

            if not key:
                continue

            if key not in groups:
                groups[key] = CorrelationGroup(
                    correlation_key=key,
                    correlation_type="trace_id",
                )
            groups[key].add(record)

    # Compute time spans and sort
    result = list(groups.values())
    for group in result:
        group.compute_time_span()
        group.records.sort(
            key=lambda r: r.timestamp_parsed or r.timestamp or ""
        )

    result.sort(
        key=lambda g: (
            min(
                (r.timestamp_parsed for r in g.records if r.timestamp_parsed),
                default=None,
            )
            or ""
        )
    )

    return result


def correlate_by_timestamp(
    records_by_file: dict[str, list[LogRecord]],
    window_ms: float = 1000,
) -> list[CorrelationGroup]:
    """Correlate records across files by timestamp proximity.

    Records from different files that occur within window_ms of each other
    are grouped together.

    Args:
        records_by_file: Dict mapping file paths to their parsed records.
        window_ms: Time window in milliseconds for correlation.

    Returns:
        List of CorrelationGroup objects.
    """
    # Collect all records with timestamps
    all_records = []
    for file_path, records in records_by_file.items():
        for record in records:
            if record.timestamp_parsed:
                all_records.append(record)

    if not all_records:
        return []

    # Sort by timestamp
    all_records.sort(key=lambda r: r.timestamp_parsed)

    groups = []
    current_group = None
    window = timedelta(milliseconds=window_ms)

    for record in all_records:
        if current_group is None:
            current_group = CorrelationGroup(
                correlation_key=f"ts_{record.timestamp_parsed.isoformat()}",
                correlation_type="timestamp",
            )
            current_group.add(record)
        else:
            # Check if within window of the group's last record
            last_ts = max(
                r.timestamp_parsed
                for r in current_group.records
                if r.timestamp_parsed
            )
            if record.timestamp_parsed - last_ts <= window:
                current_group.add(record)
            else:
                # Only keep groups with records from multiple files
                if len(current_group.files) > 1:
                    current_group.compute_time_span()
                    groups.append(current_group)

                current_group = CorrelationGroup(
                    correlation_key=f"ts_{record.timestamp_parsed.isoformat()}",
                    correlation_type="timestamp",
                )
                current_group.add(record)

    # Don't forget the last group
    if current_group and len(current_group.files) > 1:
        current_group.compute_time_span()
        groups.append(current_group)

    return groups


def correlate_files(
    file_paths: list[str],
    method: str = "auto",
    window_ms: float = 1000,
) -> CorrelationResult:
    """Correlate log records across multiple files.

    Args:
        file_paths: List of log file paths to analyze.
        method: "trace_id", "timestamp", or "auto" (tries trace_id first).
        window_ms: Time window for timestamp correlation.

    Returns:
        CorrelationResult with groups and statistics.
    """
    # Parse all files
    records_by_file = {}
    total_records = 0

    for path in file_paths:
        records = parse_file(path)
        records_by_file[path] = records
        total_records += len(records)

    groups = []

    if method == "auto":
        # Try trace_id first
        trace_groups = correlate_by_trace_id(records_by_file)
        if trace_groups:
            groups = trace_groups
        else:
            # Fall back to timestamp
            groups = correlate_by_timestamp(records_by_file, window_ms)
    elif method == "trace_id":
        groups = correlate_by_trace_id(records_by_file)
    elif method == "timestamp":
        groups = correlate_by_timestamp(records_by_file, window_ms)

    correlated_records = sum(len(g.records) for g in groups)

    return CorrelationResult(
        groups=groups,
        total_records=total_records,
        correlated_records=correlated_records,
        uncorrelated_records=total_records - correlated_records,
        files_analyzed=file_paths,
    )


def build_request_timeline(group: CorrelationGroup) -> list[dict]:
    """Build a timeline from a correlation group.

    Returns list of timeline entries sorted by timestamp.
    """
    timeline = []

    for record in group.records:
        entry = {
            "timestamp": record.timestamp,
            "level": record.level,
            "message": record.message[:200],
            "source": record.source,
            "file": record.file_path,
            "line": record.line_number,
        }
        timeline.append(entry)

    timeline.sort(key=lambda e: e["timestamp"] or "")
    return timeline
