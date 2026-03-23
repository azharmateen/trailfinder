"""CLI for trailfinder: log analyzer."""

import os
import sys
import time

import click
from rich.console import Console

from . import __version__
from .parser import parse_file, stream_file
from .searcher import search_file
from .correlator import correlate_files, build_request_timeline
from .stats import compute_stats_from_file, compute_error_trend
from .formatter import (
    print_records,
    print_search_results,
    print_stats,
    records_to_json,
    records_to_csv,
    records_to_html_timeline,
)

console = Console()


@click.group()
@click.version_option(version=__version__)
def cli():
    """Trailfinder - Log analyzer: parse, structure, correlate, and search logs."""
    pass


@cli.command()
@click.argument("logfile", type=click.Path(exists=True))
@click.option("--format", "output_format", type=click.Choice(["rich", "json", "csv", "html"]), default="rich", help="Output format.")
@click.option("--max-lines", default=None, type=int, help="Maximum lines to parse.")
@click.option("--output", "-o", default=None, help="Output file path (for json/csv/html).")
def parse(logfile, output_format, max_lines, output):
    """Parse a log file into structured records."""
    records = parse_file(logfile, max_lines=max_lines)

    if not records:
        console.print("[yellow]No records found.[/yellow]")
        return

    console.print(f"[dim]Parsed {len(records)} records (format: {records[0].pattern_name})[/dim]\n")

    if output_format == "rich":
        print_records(records, console, max_records=max_lines or 100)
    elif output_format == "json":
        data = records_to_json(records)
        if output:
            with open(output, "w") as f:
                f.write(data)
            console.print(f"[green]Written to {output}[/green]")
        else:
            click.echo(data)
    elif output_format == "csv":
        data = records_to_csv(records)
        if output:
            with open(output, "w") as f:
                f.write(data)
            console.print(f"[green]Written to {output}[/green]")
        else:
            click.echo(data)
    elif output_format == "html":
        data = records_to_html_timeline(records, title=os.path.basename(logfile))
        out_path = output or f"{logfile}.html"
        with open(out_path, "w") as f:
            f.write(data)
        console.print(f"[green]HTML timeline written to {out_path}[/green]")


@cli.command()
@click.argument("query")
@click.argument("logfile", type=click.Path(exists=True))
@click.option("--regex", "-r", is_flag=True, help="Treat query as regex.")
@click.option("--case-sensitive", "-s", is_flag=True, help="Case-sensitive search.")
@click.option("--level", "-l", default=None, help="Filter by log level.")
@click.option("--source", default=None, help="Filter by source.")
@click.option("--context", "-C", default=0, type=int, help="Context lines around match.")
@click.option("--format", "output_format", type=click.Choice(["rich", "json"]), default="rich")
def search(query, logfile, regex, case_sensitive, level, source, context, output_format):
    """Search logs for a query string or regex."""
    result = search_file(
        logfile,
        query=query,
        is_regex=regex,
        case_sensitive=case_sensitive,
        level=level,
        source=source,
        context_lines=context,
    )

    if output_format == "rich":
        print_search_results(result, console)
    else:
        matches = []
        for m in result.matches:
            matches.append({
                "line": m.record.line_number,
                "level": m.record.level,
                "timestamp": m.record.timestamp,
                "message": m.record.message,
                "source": m.record.source,
            })
        click.echo(
            __import__("json").dumps(
                {"query": query, "matches": matches, "total": result.match_count},
                indent=2,
            )
        )


@cli.command()
@click.argument("logfiles", nargs=-1, required=True, type=click.Path(exists=True))
@click.option("--method", type=click.Choice(["auto", "trace_id", "timestamp"]), default="auto", help="Correlation method.")
@click.option("--window", default=1000, type=float, help="Timestamp window in ms (for timestamp method).")
def correlate(logfiles, method, window):
    """Correlate logs across multiple files."""
    if len(logfiles) < 2:
        console.print("[red]Need at least 2 log files to correlate.[/red]")
        sys.exit(1)

    console.print(f"[dim]Correlating {len(logfiles)} files...[/dim]\n")

    result = correlate_files(list(logfiles), method=method, window_ms=window)

    console.print(
        f"[bold]Correlation Results[/bold]\n"
        f"  Files analyzed: {len(result.files_analyzed)}\n"
        f"  Total records: {result.total_records}\n"
        f"  Correlated: {result.correlated_records}\n"
        f"  Uncorrelated: {result.uncorrelated_records}\n"
        f"  Correlation rate: {result.correlation_rate:.1%}\n"
        f"  Groups found: {len(result.groups)}\n"
    )

    for i, group in enumerate(result.groups[:20], 1):
        console.print(
            f"\n[cyan]Group {i}[/cyan]: {group.correlation_type} = "
            f"[bold]{group.correlation_key}[/bold]"
        )
        console.print(
            f"  Records: {len(group.records)} | "
            f"Files: {len(group.files)} | "
            f"Span: {group.time_span_ms:.0f}ms" if group.time_span_ms else ""
        )

        timeline = build_request_timeline(group)
        for entry in timeline[:10]:
            level_str = entry.get("level", "???")
            color = {"ERROR": "red", "WARNING": "yellow", "INFO": "green"}.get(
                level_str, "white"
            )
            console.print(
                f"    [{color}]{entry.get('timestamp', '---'):>25} "
                f"{level_str:>7}[/{color}] "
                f"{entry.get('message', '')[:80]}"
            )

    if len(result.groups) > 20:
        console.print(f"\n[dim]... and {len(result.groups) - 20} more groups[/dim]")


@cli.command()
@click.argument("logfile", type=click.Path(exists=True))
@click.option("--format", "output_format", type=click.Choice(["rich", "json"]), default="rich")
@click.option("--error-trend/--no-error-trend", default=False, help="Show error rate trend.")
def stats(logfile, output_format, error_trend):
    """Show log file statistics."""
    log_stats = compute_stats_from_file(logfile)

    if output_format == "rich":
        print_stats(log_stats, console)

        if error_trend:
            from .parser import parse_file as pf
            records = pf(logfile)
            trend = compute_error_trend(records, bucket_minutes=5)
            if trend:
                console.print("\n[bold]Error Rate Trend (5-min buckets):[/bold]")
                for bucket in trend:
                    rate = bucket["error_rate"]
                    bar_len = int(rate * 50)
                    bar = "#" * bar_len
                    color = "green" if rate < 0.05 else "yellow" if rate < 0.2 else "red"
                    console.print(
                        f"  {bucket['start'][:16]} [{color}]{bar:50s}[/{color}] "
                        f"{rate:.1%} ({bucket['errors']}/{bucket['total']})"
                    )
    else:
        import json
        click.echo(json.dumps(log_stats.to_dict(), indent=2, default=str))


@cli.command()
@click.argument("logfile", type=click.Path(exists=True))
@click.option("--level", "-l", default=None, help="Filter by level.")
@click.option("--follow/--no-follow", "-f", default=False, help="Follow file for new lines.")
def tail(logfile, level, follow):
    """Show recent log entries (like tail -f)."""
    records = parse_file(logfile)

    # Show last 20 records
    display = records[-20:]
    if level:
        display = [r for r in display if r.level == level.upper()]

    print_records(display, console)

    if follow:
        console.print("\n[dim]Following log... (Ctrl+C to stop)[/dim]")
        last_size = os.path.getsize(logfile)

        try:
            while True:
                time.sleep(0.5)
                current_size = os.path.getsize(logfile)

                if current_size > last_size:
                    with open(logfile, "r") as f:
                        f.seek(last_size)
                        new_lines = f.readlines()

                    from .parser import parse_lines
                    new_records = parse_lines(new_lines)
                    if level:
                        new_records = [
                            r for r in new_records if r.level == level.upper()
                        ]
                    print_records(new_records, console)
                    last_size = current_size

        except KeyboardInterrupt:
            console.print("\n[dim]Stopped.[/dim]")


def main():
    """Entry point."""
    cli()


if __name__ == "__main__":
    main()
