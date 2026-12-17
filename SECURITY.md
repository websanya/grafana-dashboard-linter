# Security policy

## Supported versions

Security fixes apply to the latest `0.x` release of `grafana-dashboard-linter`.

## Reporting a vulnerability

Do not open a public GitHub issue for a security vulnerability.

Use GitHub Private Vulnerability Reporting in the repository Security tab (`Report a vulnerability`). If you cannot use that form, send a note through the contact link on https://websanya.ru with the subject `grafana-dashboard-linter security report`.

Include steps to reproduce, the affected version, and a minimal dashboard JSON sample. I aim to acknowledge reports within 72 hours and publish a fix once verified.

## Security design notes

- Pure Python 3.12+ standard library with zero third-party runtime dependencies and zero subprocess execution.
- Dashboard files are opened with `O_NOFOLLOW` (where supported) and bounded by `max_file_bytes` (default 16 MiB) to prevent symlink traversal and memory exhaustion in CI.
- The composite GitHub Action (`action.yml`) passes all inputs strictly through environment variables (`env:`), never via shell string interpolation.
