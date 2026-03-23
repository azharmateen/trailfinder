"""Pattern library: 15+ log format patterns with named capture groups and auto-detection."""

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LogPattern:
    """A named log format pattern."""
    name: str
    regex: re.Pattern
    description: str
    timestamp_format: Optional[str] = None
    priority: int = 0  # Higher = tried first during auto-detection
    field_map: dict = field(default_factory=dict)


# All patterns use named capture groups for structured extraction
PATTERNS: list[LogPattern] = [
    # 1. JSON structured log (e.g., from structured logging libraries)
    LogPattern(
        name="json",
        regex=re.compile(r"^\s*\{.*\}\s*$"),
        description="JSON structured log line",
        priority=10,
    ),

    # 2. Apache/Nginx Combined Log Format
    LogPattern(
        name="apache_combined",
        regex=re.compile(
            r'^(?P<remote_addr>\S+)\s+\S+\s+(?P<remote_user>\S+)\s+'
            r'\[(?P<timestamp>[^\]]+)\]\s+'
            r'"(?P<method>\S+)\s+(?P<path>\S+)\s+(?P<protocol>[^"]+)"\s+'
            r'(?P<status>\d{3})\s+(?P<bytes>\d+|-)\s+'
            r'"(?P<referer>[^"]*)"\s+"(?P<user_agent>[^"]*)"'
        ),
        description="Apache/Nginx combined access log",
        timestamp_format="%d/%b/%Y:%H:%M:%S %z",
        priority=8,
    ),

    # 3. Apache/Nginx Common Log Format
    LogPattern(
        name="apache_common",
        regex=re.compile(
            r'^(?P<remote_addr>\S+)\s+\S+\s+(?P<remote_user>\S+)\s+'
            r'\[(?P<timestamp>[^\]]+)\]\s+'
            r'"(?P<method>\S+)\s+(?P<path>\S+)\s+(?P<protocol>[^"]+)"\s+'
            r'(?P<status>\d{3})\s+(?P<bytes>\d+|-)'
        ),
        description="Apache/Nginx common access log",
        timestamp_format="%d/%b/%Y:%H:%M:%S %z",
        priority=7,
    ),

    # 4. Syslog (RFC 3164)
    LogPattern(
        name="syslog_rfc3164",
        regex=re.compile(
            r'^(?P<timestamp>[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+'
            r'(?P<hostname>\S+)\s+'
            r'(?P<program>[^\[:]+)(?:\[(?P<pid>\d+)\])?\s*:\s*'
            r'(?P<message>.*)'
        ),
        description="Syslog RFC 3164 format",
        timestamp_format="%b %d %H:%M:%S",
        priority=6,
    ),

    # 5. Syslog (RFC 5424)
    LogPattern(
        name="syslog_rfc5424",
        regex=re.compile(
            r'^<(?P<priority>\d+)>(?P<version>\d+)\s+'
            r'(?P<timestamp>\S+)\s+'
            r'(?P<hostname>\S+)\s+'
            r'(?P<app_name>\S+)\s+'
            r'(?P<proc_id>\S+)\s+'
            r'(?P<msg_id>\S+)\s+'
            r'(?:\[(?P<structured_data>[^\]]*)\]|-)\s*'
            r'(?P<message>.*)'
        ),
        description="Syslog RFC 5424 format",
        priority=5,
    ),

    # 6. Python logging default format
    LogPattern(
        name="python_logging",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[,\.]\d{3})\s+'
            r'(?P<level>DEBUG|INFO|WARNING|ERROR|CRITICAL)\s+'
            r'(?P<logger>\S+)\s+'
            r'(?P<message>.*)'
        ),
        description="Python logging default format",
        timestamp_format="%Y-%m-%d %H:%M:%S,%f",
        priority=9,
    ),

    # 7. Python logging with module:line
    LogPattern(
        name="python_logging_detailed",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[,\.]\d{3})\s+-\s+'
            r'(?P<logger>\S+)\s+-\s+'
            r'(?P<level>DEBUG|INFO|WARNING|ERROR|CRITICAL)\s+-\s+'
            r'(?P<message>.*)'
        ),
        description="Python logging with dash separators",
        timestamp_format="%Y-%m-%d %H:%M:%S,%f",
        priority=9,
    ),

    # 8. Rails log format
    LogPattern(
        name="rails",
        regex=re.compile(
            r'^(?P<level>[DIWEF]),\s*'
            r'\[(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+)\s+'
            r'#(?P<pid>\d+)\]\s+'
            r'(?P<severity>\w+)\s+--\s+'
            r'(?:(?P<logger>\S+):\s+)?'
            r'(?P<message>.*)'
        ),
        description="Ruby on Rails log format",
        priority=6,
    ),

    # 9. Nginx error log
    LogPattern(
        name="nginx_error",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+'
            r'\[(?P<level>\w+)\]\s+'
            r'(?P<pid>\d+)#(?P<tid>\d+):\s+'
            r'(?:\*(?P<connection>\d+)\s+)?'
            r'(?P<message>.*)'
        ),
        description="Nginx error log format",
        timestamp_format="%Y/%m/%d %H:%M:%S",
        priority=7,
    ),

    # 10. Docker / Kubernetes JSON log
    LogPattern(
        name="docker_json",
        regex=re.compile(
            r'^\{"log":"(?P<message>[^"]*)",'
            r'"stream":"(?P<stream>[^"]*)",'
            r'"time":"(?P<timestamp>[^"]*)"\}'
        ),
        description="Docker/Kubernetes JSON log",
        priority=8,
    ),

    # 11. Java/Log4j format
    LogPattern(
        name="log4j",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[,\.]\d{3})\s+'
            r'\[(?P<thread>[^\]]+)\]\s+'
            r'(?P<level>TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+'
            r'(?P<logger>\S+)\s+-\s+'
            r'(?P<message>.*)'
        ),
        description="Java Log4j / Logback format",
        timestamp_format="%Y-%m-%d %H:%M:%S,%f",
        priority=8,
    ),

    # 12. Go standard log
    LogPattern(
        name="go_log",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+'
            r'(?:(?P<file>\S+\.go):(?P<line>\d+):\s+)?'
            r'(?P<message>.*)'
        ),
        description="Go standard library log",
        timestamp_format="%Y/%m/%d %H:%M:%S",
        priority=4,
    ),

    # 13. ISO timestamp with level (generic)
    LogPattern(
        name="iso_level",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+'
            r'(?P<level>TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\s+'
            r'(?P<message>.*)'
        ),
        description="ISO 8601 timestamp with log level",
        priority=5,
    ),

    # 14. Heroku-style (source[component]: message)
    LogPattern(
        name="heroku",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+[+-]\d{2}:\d{2})\s+'
            r'(?P<source>\w+)\[(?P<component>[^\]]+)\]:\s+'
            r'(?P<message>.*)'
        ),
        description="Heroku log drain format",
        priority=6,
    ),

    # 15. AWS CloudWatch style
    LogPattern(
        name="cloudwatch",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z)\s+'
            r'(?P<request_id>[a-f0-9-]+)\s+'
            r'(?P<level>INFO|ERROR|WARN|DEBUG)\s+'
            r'(?P<message>.*)'
        ),
        description="AWS CloudWatch / Lambda log format",
        priority=6,
    ),

    # 16. Simple timestamp + message (fallback)
    LogPattern(
        name="simple_timestamp",
        regex=re.compile(
            r'^(?P<timestamp>\d{4}[-/]\d{2}[-/]\d{2}[\sT]\d{2}:\d{2}:\d{2}(?:[,\.]\d+)?)\s+'
            r'(?P<message>.*)'
        ),
        description="Simple timestamp + message (fallback)",
        priority=1,
    ),

    # 17. Bare message (last resort)
    LogPattern(
        name="bare",
        regex=re.compile(r'^(?P<message>.+)$'),
        description="Bare message line (no structure detected)",
        priority=0,
    ),
]


# Level normalization map
LEVEL_MAP = {
    "D": "DEBUG",
    "I": "INFO",
    "W": "WARNING",
    "E": "ERROR",
    "F": "FATAL",
    "WARN": "WARNING",
    "CRITICAL": "FATAL",
    "TRACE": "DEBUG",
}


def normalize_level(level: Optional[str]) -> Optional[str]:
    """Normalize log level to standard: DEBUG, INFO, WARNING, ERROR, FATAL."""
    if not level:
        return None
    upper = level.upper().strip()
    return LEVEL_MAP.get(upper, upper)


def get_patterns_by_priority() -> list[LogPattern]:
    """Get patterns sorted by priority (highest first), excluding JSON and bare."""
    return sorted(
        [p for p in PATTERNS if p.name not in ("json", "bare")],
        key=lambda p: p.priority,
        reverse=True,
    )


def detect_format(lines: list[str], sample_size: int = 20) -> LogPattern:
    """Auto-detect log format by trying patterns against sample lines.

    Returns the best matching LogPattern.
    """
    sample = [l.strip() for l in lines[:sample_size] if l.strip()]

    if not sample:
        return PATTERNS[-1]  # bare

    # Check JSON first
    json_count = sum(1 for l in sample if l.startswith("{") and l.endswith("}"))
    if json_count > len(sample) * 0.5:
        return PATTERNS[0]  # json

    # Try each pattern by priority
    best_pattern = None
    best_score = 0

    for pattern in get_patterns_by_priority():
        matches = sum(1 for l in sample if pattern.regex.match(l))
        score = matches / len(sample)

        if score > best_score:
            best_score = score
            best_pattern = pattern

    if best_pattern and best_score > 0.3:
        return best_pattern

    # Fallback to bare
    return PATTERNS[-1]
