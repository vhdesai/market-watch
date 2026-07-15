# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability, please report it responsibly:

1. **Do not** open a public issue for security vulnerabilities
2. Email the maintainer directly or use [GitHub's private vulnerability reporting](https://github.com/vhdesai/mlx-stock-alerts/security/advisories/new)
3. Include:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

## Response Timeline

- **Acknowledgment:** Within 48 hours
- **Assessment:** Within 1 week
- **Fix/Disclosure:** Coordinated with reporter

## Security Considerations

### Data Handling

- All inference runs locally on Apple Silicon — no data sent to cloud APIs
- The SQLite database (`data/stock_alerts.db`) contains trade history and may include
  financial decision reasoning — treat as sensitive
- yfinance market data is publicly available; no API keys required
- No user authentication or personal data is collected by this system

### Model Security

- Models are downloaded from HuggingFace Hub (`mlx-community` organization)
- Verify model checksums after download if operating in a high-security environment
- Treat model outputs, news, RSS content, and tool results as untrusted input.
- Use typed tool contracts and a strict read-only allow-list; do not expose shell,
  arbitrary filesystem-write, brokerage, or general network tools to agents.
- Validate all agent outputs before persistence or notification, and fail closed on
  invalid schemas, stale evidence, or missing policy checks.

### Network Access

- **yfinance:** Outbound HTTPS to Yahoo Finance for price/historical data
- **HuggingFace Hub:** Outbound HTTPS during model download only (one-time)
- **No inbound connections:** The system does not listen on any network port

### Notifications

- macOS notifications use `osascript` (AppleScript) — this has access to the
  notification system but no elevated privileges
- Escape notification content before passing it to AppleScript.
- Alerts are research-only and must say that no order has been placed.
- Deliver only persisted, policy-validated `pending_review` alerts; never construct
  an alert directly from free-form model output.

### Human Oversight and Auditability

- The system is alerts-only: it must not integrate with brokerages or order-routing
  services.
- Persist immutable audit events for tool calls, evidence capture, policy decisions,
  notification attempts, and human review actions.
- Only the human-review interface may record `approved`, `rejected`, `deferred`, or
  `false_positive`.
- Never let online feedback autonomously change prompts, thresholds, policies, or
  models. Evaluate changes offline, version them, and require human sign-off.

### Configuration

- `config.yaml` contains no secrets (only ticker symbols, model names, thresholds)
- If you add API keys for premium data sources, use `.env` files (git-ignored)
- Never commit credentials to the repository

### Dependencies

- All Python dependencies are declared in `requirements.txt`
- Regularly update dependencies to patch known vulnerabilities
- Run `pip audit` to check for known CVEs in dependencies

## Best Practices

- Keep secrets in `.env` files, never in code or config
- Review PR diffs before merging to ensure no credentials are included
- Use `pip audit` periodically to scan dependencies
- Monitor memory usage with `scripts/memory_monitor.py` to detect anomalous resource consumption
