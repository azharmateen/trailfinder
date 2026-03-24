# trailfinder

[![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-blue?logo=anthropic&logoColor=white)](https://claude.ai/code)


Log analyzer: parse, structure, correlate, and search logs from multiple sources.

## Features

- **Auto-detect 17+ log formats**: JSON, Apache/Nginx, syslog, Python, Rails, Log4j, Go, Docker, CloudWatch, and more
- **Full-text search** with regex support, level/time/source filters, context lines
- **Cross-file correlation** by trace_id, request_id, or timestamp proximity
- **Statistics**: error rate, top errors, busiest periods, hourly distribution, source breakdown
- **Multiple outputs**: Rich terminal (color-coded), JSON, CSV, HTML timeline
- **Tail mode**: follow log files in real time with optional level filter

## Installation

```bash
pip install -e .
```

## Quick Start

```bash
# Parse and display a log file
trailfinder parse server.log

# Search for errors
trailfinder search "connection refused" server.log
trailfinder search "timeout" server.log --level ERROR --context 3

# Regex search
trailfinder search "status=[45]\d\d" access.log --regex

# Correlate logs across files
trailfinder correlate api.log worker.log nginx.log

# View statistics
trailfinder stats server.log
trailfinder stats server.log --error-trend

# Tail with live follow
trailfinder tail server.log --follow --level ERROR

# Export to JSON/CSV/HTML
trailfinder parse server.log --format json -o parsed.json
trailfinder parse server.log --format html -o timeline.html
```

## Supported Log Formats

| Format | Example |
|--------|---------|
| JSON structured | `{"timestamp":"...","level":"INFO","message":"..."}` |
| Apache/Nginx combined | `127.0.0.1 - - [10/Oct/2025:...] "GET / HTTP/1.1" 200 ...` |
| Syslog RFC 3164 | `Oct 10 14:33:22 host sshd[1234]: message` |
| Python logging | `2025-10-10 14:33:22,123 INFO module message` |
| Log4j / Logback | `2025-10-10 14:33:22,123 [main] INFO com.app - message` |
| Rails | `I, [2025-10-10T14:33:22.123 #1234] INFO -- : message` |
| Nginx error | `2025/10/10 14:33:22 [error] 1234#0: message` |
| Docker/K8s JSON | `{"log":"message","stream":"stdout","time":"..."}` |
| Go standard | `2025/10/10 14:33:22 file.go:42: message` |
| AWS CloudWatch | `2025-10-10T14:33:22.123Z request-id INFO message` |
| And more... | ISO timestamps, Heroku, syslog RFC 5424, bare messages |

## License

MIT
