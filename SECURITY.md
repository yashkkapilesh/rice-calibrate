# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/rice-calibrate.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `rice-calibrate` CLI and library (`src/rice_calibrate`), the generated
HTML/SVG/Markdown reports, the offline viewer (`web/index.html` and `src/rice_calibrate/viewer/`),
the composite GitHub Action (`action.yml`) and the Agent Skill instructions.

Out of scope: vulnerabilities in third-party LLM providers, GitHub-hosted runners, or in CSV
files that you choose to process.

## Threat model (local-first)

- **Inputs are untrusted.** CSVs are parsed with the standard `csv` module and plain string
  handling: no `eval`/`exec`, no `pickle`, no shell, no spreadsheet formula evaluation. Files
  are capped at 5 MiB and 20,000 rows, cell values are length-limited, and unreadable rows
  become warnings rather than crashes.
- **Reports are XSS-safe.** Every value from a CSV is HTML-escaped in the HTML report and SVG
  card and has `<` and `|` escaped in Markdown. The HTML report contains no JavaScript and
  ships a strict Content-Security-Policy (`default-src 'none'; style-src 'unsafe-inline';
  img-src data:; font-src data:`).
- **The viewer** runs inline scripts only (`script-src 'unsafe-inline'`, no remote code, no
  network: `default-src 'none'`). It builds the page with `textContent` and
  `createElementNS`, never `innerHTML`, so CSV content cannot inject markup. Files are read
  with `FileReader` and never leave the browser.
- **No network by default.** The only network code is the optional `--llm` commentary. It
  sends aggregate numbers only (no initiative names, notes, ids or rows; PM names replaced by
  "PM A", "PM B"... unless `--llm-names`), requires HTTPS (plain HTTP only for `localhost`,
  e.g. Ollama) and has a 60-second timeout. API keys are read from environment variables and
  are never written to disk, logs or reports.
- **GitHub Action.** Inputs reach the shell through environment variables (never interpolated
  into scripts), globbing is disabled, and the action installs rice-calibrate from its own
  checkout. Third-party actions are pinned by commit SHA.
