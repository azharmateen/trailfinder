"""Output: Rich terminal (color by level), JSON, CSV, HTML timeline visualization."""

import csv
import io
import json
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from .parser import LogRecord
from .searcher import SearchResult, SearchMatch
from .stats import LogStats


# Level to Rich color mapping
LEVEL_COLORS = {
    "DEBUG": "dim",
    "INFO": "green",
    "WARNING": "yellow",
    "ERROR": "red",
    "FATAL": "bold red",
}


def format_record_rich(record: LogRecord, console: Optional[Console] = None) -> str:
    """Format a single record for Rich terminal output."""
    c = console or Console()

    level = record.level or "???"
    color = LEVEL_COLORS.get(level, "white")
    ts = record.timestamp or "---"
    source = record.source or ""

    parts = []
    if ts != "---":
        parts.append(f"[dim]{ts}[/dim]")
    parts.append(f"[{color}]{level:>7}[/{color}]")
    if source:
        parts.append(f"[cyan]{source}[/cyan]")
    parts.append(record.message)

    return " ".join(parts)


def print_records(
    records: list[LogRecord],
    console: Optional[Console] = None,
    max_records: Optional[int] = None,
) -> None:
    """Print log records with Rich color formatting."""
    c = console or Console()

    displayed = records[:max_records] if max_records else records
    for record in displayed:
        c.print(format_record_rich(record, c))

    if max_records and len(records) > max_records:
        c.print(f"\n[dim]... and {len(records) - max_records} more records[/dim]")


def print_search_results(
    result: SearchResult,
    console: Optional[Console] = None,
) -> None:
    """Print search results with highlighting and context."""
    c = console or Console()

    c.print(
        f"\n[bold]Found {result.match_count} match(es)[/bold] "
        f"in {result.total_lines} lines"
    )

    if result.filters_applied:
        filters_str = ", ".join(
            f"{k}={v}" for k, v in result.filters_applied.items()
        )
        c.print(f"[dim]Filters: {filters_str}[/dim]")

    c.print()

    for match in result.matches:
        # Context before
        for ctx in match.context_before:
            c.print(f"  [dim]{ctx.line_number:>6} | {ctx.raw}[/dim]")

        # The match itself
        level = match.record.level or "???"
        color = LEVEL_COLORS.get(level, "white")
        c.print(
            f"  [{color}]{match.record.line_number:>6} > {match.record.raw}[/{color}]"
        )

        # Context after
        for ctx in match.context_after:
            c.print(f"  [dim]{ctx.line_number:>6} | {ctx.raw}[/dim]")

        if match.context_before or match.context_after:
            c.print("  [dim]---[/dim]")


def print_stats(stats: LogStats, console: Optional[Console] = None) -> None:
    """Print log statistics with Rich formatting."""
    c = console or Console()

    # Overview panel
    overview = []
    overview.append(f"Total records: {stats.total_records}")
    overview.append(f"Detected format: {stats.detected_format}")
    if stats.time_range_start and stats.time_range_end:
        overview.append(f"Time range: {stats.time_range_start} to {stats.time_range_end}")
    overview.append(f"Unique messages: {stats.unique_messages}")
    overview.append(f"Unique trace IDs: {stats.unique_trace_ids}")
    overview.append(f"Error rate: {stats.error_rate:.2%}")

    c.print(Panel("\n".join(overview), title="Log Statistics", border_style="blue"))

    # Level distribution
    if stats.level_counts:
        level_table = Table(title="Level Distribution", box=box.SIMPLE)
        level_table.add_column("Level", style="bold")
        level_table.add_column("Count", justify="right")
        level_table.add_column("Percentage", justify="right")

        for level, count in stats.level_counts.items():
            pct = count / stats.total_records * 100 if stats.total_records else 0
            color = LEVEL_COLORS.get(level, "white")
            level_table.add_row(
                f"[{color}]{level}[/{color}]",
                str(count),
                f"{pct:.1f}%",
            )
        c.print(level_table)

    # Top errors
    if stats.top_errors:
        error_table = Table(title="Top Errors", box=box.SIMPLE)
        error_table.add_column("Count", justify="right", style="red")
        error_table.add_column("Message")

        for err in stats.top_errors[:5]:
            error_table.add_row(str(err["count"]), err["message"][:100])
        c.print(error_table)

    # Busiest minutes
    if stats.busiest_minutes:
        busy_table = Table(title="Busiest Minutes", box=box.SIMPLE)
        busy_table.add_column("Minute")
        busy_table.add_column("Records", justify="right")

        for entry in stats.busiest_minutes[:5]:
            busy_table.add_row(entry["minute"], str(entry["count"]))
        c.print(busy_table)

    # Source distribution
    if stats.source_counts:
        src_table = Table(title="Sources", box=box.SIMPLE)
        src_table.add_column("Source", style="cyan")
        src_table.add_column("Count", justify="right")

        for src, count in list(stats.source_counts.items())[:10]:
            src_table.add_row(src, str(count))
        c.print(src_table)


def records_to_json(records: list[LogRecord], indent: int = 2) -> str:
    """Convert records to JSON string."""
    data = [r.to_dict() for r in records]
    return json.dumps(data, indent=indent, default=str)


def records_to_csv(records: list[LogRecord]) -> str:
    """Convert records to CSV string."""
    output = io.StringIO()
    fieldnames = [
        "line_number", "timestamp", "level", "source",
        "message", "trace_id", "pattern_name", "file_path",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()

    for record in records:
        writer.writerow({
            "line_number": record.line_number,
            "timestamp": record.timestamp or "",
            "level": record.level or "",
            "source": record.source or "",
            "message": record.message,
            "trace_id": record.trace_id or "",
            "pattern_name": record.pattern_name or "",
            "file_path": record.file_path or "",
        })

    return output.getvalue()


def records_to_html_timeline(records: list[LogRecord], title: str = "Log Timeline") -> str:
    """Generate an HTML timeline visualization of log records."""
    rows = []
    for record in records:
        level = record.level or "INFO"
        color_map = {
            "DEBUG": "#6c757d",
            "INFO": "#28a745",
            "WARNING": "#ffc107",
            "ERROR": "#dc3545",
            "FATAL": "#721c24",
        }
        color = color_map.get(level, "#6c757d")
        ts = record.timestamp or ""
        source = record.source or ""
        msg = record.message.replace("<", "&lt;").replace(">", "&gt;")

        rows.append(
            f'<tr>'
            f'<td class="ts">{ts}</td>'
            f'<td><span class="level" style="background:{color};color:white;'
            f'padding:2px 8px;border-radius:3px;font-size:12px">{level}</span></td>'
            f'<td class="source">{source}</td>'
            f'<td class="msg">{msg}</td>'
            f'</tr>'
        )

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ font-family: monospace; margin: 20px; background: #1e1e1e; color: #d4d4d4; }}
  h1 {{ color: #569cd6; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th {{ text-align: left; padding: 8px; border-bottom: 2px solid #444; color: #569cd6; }}
  td {{ padding: 4px 8px; border-bottom: 1px solid #333; font-size: 13px; }}
  .ts {{ color: #808080; white-space: nowrap; }}
  .source {{ color: #4ec9b0; }}
  .msg {{ max-width: 600px; word-break: break-word; }}
</style>
</head>
<body>
<h1>{title}</h1>
<p>Total records: {len(records)}</p>
<table>
<tr><th>Timestamp</th><th>Level</th><th>Source</th><th>Message</th></tr>
{"".join(rows)}
</table>
</body>
</html>"""

    return html
