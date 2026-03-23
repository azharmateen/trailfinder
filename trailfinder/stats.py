"""Log statistics: error rates, top messages, latency, busiest periods, volume trends."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from .parser import LogRecord, parse_file


@dataclass
class LogStats:
    """Comprehensive log file statistics."""
    total_lines: int = 0
    total_records: int = 0
    time_range_start: Optional[datetime] = None
    time_range_end: Optional[datetime] = None

    # Level distribution
    level_counts: dict = field(default_factory=dict)

    # Error analysis
    error_rate: float = 0.0
    top_errors: list = field(default_factory=list)

    # Source distribution
    source_counts: dict = field(default_factory=dict)

    # Time-based
    records_per_minute: dict = field(default_factory=dict)
    busiest_minutes: list = field(default_factory=list)
    hourly_distribution: dict = field(default_factory=dict)

    # Format detection
    detected_format: str = ""

    # Message analysis
    top_messages: list = field(default_factory=list)
    unique_messages: int = 0

    # Trace/request stats
    unique_trace_ids: int = 0

    def to_dict(self) -> dict:
        d = {
            "total_lines": self.total_lines,
            "total_records": self.total_records,
            "detected_format": self.detected_format,
            "level_counts": self.level_counts,
            "error_rate": round(self.error_rate, 4),
            "top_errors": self.top_errors[:10],
            "top_messages": self.top_messages[:10],
            "unique_messages": self.unique_messages,
            "unique_trace_ids": self.unique_trace_ids,
            "source_counts": self.source_counts,
            "busiest_minutes": self.busiest_minutes[:5],
            "hourly_distribution": self.hourly_distribution,
        }
        if self.time_range_start:
            d["time_range_start"] = self.time_range_start.isoformat()
        if self.time_range_end:
            d["time_range_end"] = self.time_range_end.isoformat()
        return d


def compute_stats(records: list[LogRecord]) -> LogStats:
    """Compute comprehensive statistics from parsed log records.

    Args:
        records: List of parsed LogRecord objects.

    Returns:
        LogStats object with all computed statistics.
    """
    stats = LogStats()
    stats.total_records = len(records)

    if not records:
        return stats

    stats.detected_format = records[0].pattern_name or "unknown"

    # Level counts
    level_counter = Counter()
    source_counter = Counter()
    message_counter = Counter()
    error_messages = Counter()
    trace_ids = set()

    timestamps = []
    minute_buckets = Counter()
    hour_buckets = Counter()

    for record in records:
        stats.total_lines = max(stats.total_lines, record.line_number)

        # Levels
        if record.level:
            level_counter[record.level] += 1

        # Sources
        if record.source:
            source_counter[record.source] += 1

        # Messages (normalize for grouping)
        msg = record.message.strip()
        if msg:
            # Normalize: remove UUIDs, numbers, paths for grouping
            import re
            normalized = re.sub(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', '<UUID>', msg)
            normalized = re.sub(r'\b\d{4,}\b', '<NUM>', normalized)
            normalized = re.sub(r'/\S+', '<PATH>', normalized)
            # Truncate for counter key
            key = normalized[:150]
            message_counter[key] += 1

            if record.level in ("ERROR", "FATAL"):
                error_messages[key] += 1

        # Trace IDs
        if record.trace_id:
            trace_ids.add(record.trace_id)

        # Timestamps
        if record.timestamp_parsed:
            timestamps.append(record.timestamp_parsed)
            minute_key = record.timestamp_parsed.strftime("%Y-%m-%d %H:%M")
            minute_buckets[minute_key] += 1
            hour_key = record.timestamp_parsed.strftime("%H")
            hour_buckets[hour_key] += 1

    # Level stats
    stats.level_counts = dict(level_counter.most_common())

    # Error rate
    error_count = level_counter.get("ERROR", 0) + level_counter.get("FATAL", 0)
    stats.error_rate = error_count / len(records) if records else 0.0

    # Top errors
    stats.top_errors = [
        {"message": msg, "count": count}
        for msg, count in error_messages.most_common(10)
    ]

    # Source distribution
    stats.source_counts = dict(source_counter.most_common(20))

    # Top messages
    stats.top_messages = [
        {"message": msg, "count": count}
        for msg, count in message_counter.most_common(10)
    ]
    stats.unique_messages = len(message_counter)

    # Trace IDs
    stats.unique_trace_ids = len(trace_ids)

    # Time range
    if timestamps:
        timestamps.sort()
        stats.time_range_start = timestamps[0]
        stats.time_range_end = timestamps[-1]

    # Busiest minutes
    stats.busiest_minutes = [
        {"minute": minute, "count": count}
        for minute, count in minute_buckets.most_common(10)
    ]

    # Hourly distribution
    stats.hourly_distribution = {
        hour: hour_buckets.get(hour, 0) for hour in [f"{h:02d}" for h in range(24)]
    }

    # Records per minute
    stats.records_per_minute = dict(minute_buckets)

    return stats


def compute_stats_from_file(file_path: str) -> LogStats:
    """Compute statistics from a log file.

    Convenience wrapper that parses first.
    """
    records = parse_file(file_path)
    stats = compute_stats(records)
    return stats


def compute_error_trend(
    records: list[LogRecord], bucket_minutes: int = 5
) -> list[dict]:
    """Compute error rate over time in buckets.

    Args:
        records: Parsed log records.
        bucket_minutes: Size of each time bucket in minutes.

    Returns:
        List of {start, end, total, errors, error_rate} dicts.
    """
    timestamped = [r for r in records if r.timestamp_parsed]
    if not timestamped:
        return []

    timestamped.sort(key=lambda r: r.timestamp_parsed)
    start = timestamped[0].timestamp_parsed
    end = timestamped[-1].timestamp_parsed

    bucket_delta = timedelta(minutes=bucket_minutes)
    buckets = []

    current = start
    while current <= end:
        bucket_end = current + bucket_delta
        in_bucket = [
            r for r in timestamped
            if current <= r.timestamp_parsed < bucket_end
        ]
        total = len(in_bucket)
        errors = sum(
            1 for r in in_bucket if r.level in ("ERROR", "FATAL")
        )

        buckets.append({
            "start": current.isoformat(),
            "end": bucket_end.isoformat(),
            "total": total,
            "errors": errors,
            "error_rate": errors / total if total > 0 else 0.0,
        })

        current = bucket_end

    return buckets
