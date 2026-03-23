"""Search engine: full-text search, filter by level/time/source, regex, context lines."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .parser import LogRecord, parse_file


@dataclass
class SearchMatch:
    """A search result with the matching record and context."""
    record: LogRecord
    match_positions: list[tuple[int, int]] = field(default_factory=list)
    context_before: list[LogRecord] = field(default_factory=list)
    context_after: list[LogRecord] = field(default_factory=list)
    score: float = 1.0


@dataclass
class SearchResult:
    """Complete search result."""
    matches: list[SearchMatch]
    total_lines: int
    query: str
    filters_applied: dict = field(default_factory=dict)

    @property
    def match_count(self) -> int:
        return len(self.matches)


def search_records(
    records: list[LogRecord],
    query: str,
    is_regex: bool = False,
    case_sensitive: bool = False,
    level: Optional[str] = None,
    source: Optional[str] = None,
    after: Optional[datetime] = None,
    before: Optional[datetime] = None,
    context_lines: int = 0,
) -> SearchResult:
    """Search through parsed log records.

    Args:
        records: List of parsed LogRecord objects.
        query: Search query (plain text or regex).
        is_regex: Whether query is a regex pattern.
        case_sensitive: Case-sensitive search.
        level: Filter by log level (DEBUG, INFO, WARNING, ERROR, FATAL).
        source: Filter by source (substring match).
        after: Only records after this timestamp.
        before: Only records before this timestamp.
        context_lines: Number of context lines before/after each match.

    Returns:
        SearchResult with matching records.
    """
    filters = {}

    # Compile search pattern
    flags = 0 if case_sensitive else re.IGNORECASE
    if is_regex:
        try:
            pattern = re.compile(query, flags)
        except re.error as e:
            raise ValueError(f"Invalid regex: {e}")
        filters["regex"] = query
    else:
        # Escape for literal matching
        pattern = re.compile(re.escape(query), flags)
        filters["text"] = query

    if level:
        filters["level"] = level.upper()
    if source:
        filters["source"] = source
    if after:
        filters["after"] = after.isoformat()
    if before:
        filters["before"] = before.isoformat()

    # Index records by position for context
    record_map = {r.line_number: (idx, r) for idx, r in enumerate(records)}
    indexed_records = list(enumerate(records))

    matches = []

    for idx, record in indexed_records:
        # Apply filters
        if level and record.level != level.upper():
            continue

        if source and (not record.source or source.lower() not in record.source.lower()):
            continue

        if after and record.timestamp_parsed and record.timestamp_parsed < after:
            continue

        if before and record.timestamp_parsed and record.timestamp_parsed > before:
            continue

        # Search in message and raw line
        search_text = f"{record.message} {record.raw}"
        match = pattern.search(search_text)

        if not match:
            continue

        # Find all match positions
        positions = [(m.start(), m.end()) for m in pattern.finditer(search_text)]

        # Get context
        ctx_before = []
        ctx_after = []

        if context_lines > 0:
            start_idx = max(0, idx - context_lines)
            end_idx = min(len(records), idx + context_lines + 1)

            ctx_before = [records[i] for i in range(start_idx, idx)]
            ctx_after = [records[i] for i in range(idx + 1, end_idx)]

        matches.append(
            SearchMatch(
                record=record,
                match_positions=positions,
                context_before=ctx_before,
                context_after=ctx_after,
            )
        )

    return SearchResult(
        matches=matches,
        total_lines=len(records),
        query=query,
        filters_applied=filters,
    )


def search_file(
    file_path: str,
    query: str,
    is_regex: bool = False,
    case_sensitive: bool = False,
    level: Optional[str] = None,
    source: Optional[str] = None,
    after: Optional[datetime] = None,
    before: Optional[datetime] = None,
    context_lines: int = 0,
) -> SearchResult:
    """Search a log file.

    Convenience wrapper that parses the file first then searches.
    """
    records = parse_file(file_path)
    result = search_records(
        records,
        query=query,
        is_regex=is_regex,
        case_sensitive=case_sensitive,
        level=level,
        source=source,
        after=after,
        before=before,
        context_lines=context_lines,
    )
    return result


def grep_files(
    file_paths: list[str],
    query: str,
    is_regex: bool = False,
    case_sensitive: bool = False,
    level: Optional[str] = None,
) -> dict[str, SearchResult]:
    """Search across multiple log files.

    Returns dict mapping file path to SearchResult.
    """
    results = {}
    for path in file_paths:
        try:
            results[path] = search_file(
                path,
                query=query,
                is_regex=is_regex,
                case_sensitive=case_sensitive,
                level=level,
            )
        except (OSError, IOError) as e:
            # Skip unreadable files
            continue

    return results
