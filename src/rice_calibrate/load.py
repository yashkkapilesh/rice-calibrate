"""Read estimate and outcome CSVs, normalise their columns and join them by id.

Inputs are untrusted: files are size- and row-capped, values are parsed with plain string
handling (no eval), and bad rows become warnings instead of crashes.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from .models import Dataset, Forecast

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
MAX_WARNINGS = 50

# Canonical column -> accepted header spellings (after normalisation).
ALIASES: dict[str, tuple[str, ...]] = {
    "id": ("id", "key", "initiative_id", "ticket", "issue", "ref", "issue_key"),
    "name": ("initiative", "name", "title", "feature", "project", "summary", "bet"),
    "pm": ("pm", "owner", "product_manager", "estimator", "author", "estimated_by"),
    "team": ("team", "squad", "group", "pod", "area"),
    "period": ("quarter", "period", "cycle", "sprint", "date", "planned"),
    "reach": ("reach", "est_reach", "estimated_reach", "reach_estimate"),
    "impact": ("impact", "est_impact", "estimated_impact", "impact_estimate"),
    "confidence": ("confidence", "est_confidence", "conf", "probability", "confidence_pct"),
    "effort": ("effort", "est_effort", "estimated_effort", "effort_estimate"),
    "ease": ("ease", "est_ease"),
    "actual_reach": ("actual_reach", "reach_actual", "observed_reach", "real_reach"),
    "actual_impact": ("actual_impact", "impact_actual", "observed_impact", "real_impact"),
    "actual_effort": ("actual_effort", "effort_actual", "observed_effort", "real_effort"),
    "hit": ("hit", "success", "met", "outcome_met", "achieved", "landed"),
    "notes": ("notes", "note", "comment", "comments", "learning", "learnings"),
}
# In an outcomes file, plain "reach"/"impact"/"effort" mean the actual values.
OUTCOME_PLAIN = {"reach": "actual_reach", "impact": "actual_impact", "effort": "actual_effort"}

IMPACT_WORDS = {"massive": 3.0, "high": 2.0, "medium": 1.0, "low": 0.5, "minimal": 0.25,
                "none": 0.0, "zero": 0.0}
TRUE_WORDS = {"yes", "y", "true", "t", "1", "hit", "met", "success", "achieved"}
FALSE_WORDS = {"no", "n", "false", "f", "0", "miss", "missed", "failed", "fail"}
_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9}


class InputError(ValueError):
    """A file that cannot be used at all (missing, too big, no usable columns)."""


def norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_")


def parse_number(raw: str) -> float | None:
    """'12,400' -> 12400, '1.2k' -> 1200, '$3m' -> 3e6, '' -> None. Raises ValueError."""
    s = raw.strip().lower().replace(",", "").replace("$", "").replace("_", "").strip()
    if not s:
        return None
    mult = 1.0
    if s[-1] in _SUFFIX:
        mult = _SUFFIX[s[-1]]
        s = s[:-1].strip()
    if s.endswith("%"):
        s = s[:-1].strip()
    value = float(s) * mult
    if value != value or value in (float("inf"), float("-inf")):  # NaN / inf
        raise ValueError(raw)
    return value


def parse_impact(raw: str) -> float | None:
    word = raw.strip().lower()
    if word in IMPACT_WORDS:
        return IMPACT_WORDS[word]
    return parse_number(raw)


def parse_bool(raw: str) -> bool | None:
    s = raw.strip().lower()
    if not s:
        return None
    if s in TRUE_WORDS:
        return True
    if s in FALSE_WORDS:
        return False
    raise ValueError(raw)


def detect_confidence_scale(values: list[str], explicit: str = "auto") -> str:
    """Decide how a whole confidence column is written: 'unit' (0-1), 'ten' (1-10, ICE)
    or 'percent' (0-100). Decided per column so the same file always reads the same way."""
    if explicit != "auto":
        return explicit
    nums = []
    for v in values:
        s = v.strip()
        if not s:
            continue
        if s.endswith("%"):
            return "percent"
        try:
            nums.append(float(s))
        except ValueError:
            continue
    if not nums:
        return "percent"
    top = max(nums)
    if top <= 1:
        return "unit"
    if top <= 10:
        return "ten"
    return "percent"


def parse_confidence(raw: str, scale: str) -> float | None:
    s = raw.strip()
    if not s:
        return None
    if s.endswith("%"):
        value = float(s[:-1]) / 100
    else:
        value = float(s)
        value = value / 100 if scale == "percent" else value / 10 if scale == "ten" else value
    if not 0 <= value <= 1:
        raise ValueError(raw)
    return value


def read_csv(path: str | Path) -> tuple[list[str], list[dict[str, str]], list[int]]:
    """Return (normalised headers, rows keyed by normalised header, line numbers)."""
    p = Path(path)
    if not p.is_file():
        raise InputError(f"{path}: no such file")
    if p.stat().st_size > MAX_BYTES:
        raise InputError(f"{path}: larger than {MAX_BYTES // (1024 * 1024)} MiB")
    text = p.read_bytes().decode("utf-8-sig", errors="replace")
    return parse_csv_text(text, str(path))


def parse_csv_text(text: str, label: str = "input") -> tuple[list[str], list[dict[str, str]],
                                                             list[int]]:
    sample = text[:4096]
    delim = ","
    if sample.count(";") > sample.count(",") and sample.count(";") > sample.count("\t"):
        delim = ";"
    elif sample.count("\t") > sample.count(","):
        delim = "\t"
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        header = next(reader)
    except StopIteration:
        raise InputError(f"{label}: empty file") from None
    headers = [norm_header(h) for h in header]
    rows: list[dict[str, str]] = []
    lines: list[int] = []
    for row in reader:
        if len(rows) >= MAX_ROWS:
            raise InputError(f"{label}: more than {MAX_ROWS} rows")
        if not any(cell.strip() for cell in row):
            continue
        rows.append({h: (row[i] if i < len(row) else "") for i, h in enumerate(headers) if h})
        lines.append(reader.line_num)
    return headers, rows, lines


def _resolve(headers: list[str], outcome_file: bool = False) -> dict[str, str]:
    """Map canonical column -> header present in the file."""
    found: dict[str, str] = {}
    for canon, names in ALIASES.items():
        for name in names:
            if name in headers:
                found[canon] = name
                break
    if outcome_file:
        for plain, actual in OUTCOME_PLAIN.items():
            if actual not in found and plain in found:
                found[actual] = found.pop(plain)
            else:
                found.pop(plain, None)
        for key in ("confidence", "ease", "pm", "team", "period", "name"):
            found.pop(key, None)
    return found


class _Warn:
    def __init__(self) -> None:
        self.items: list[str] = []
        self.dropped = 0

    def __call__(self, msg: str) -> None:
        if len(self.items) < MAX_WARNINGS:
            self.items.append(msg)
        else:
            self.dropped += 1

    def final(self) -> list[str]:
        if self.dropped:
            return [*self.items, f"... and {self.dropped} more warnings"]
        return self.items


def load(estimates: str | Path, outcomes: str | Path | None = None, method: str = "auto",
         confidence_scale: str = "auto") -> Dataset:
    """Load estimates (and outcomes, joined by id) into a :class:`Dataset`."""
    headers, rows, lines = read_csv(estimates)
    est_label = Path(estimates).name
    out_data = None
    if outcomes is not None:
        out_data = read_csv(outcomes)
    return build_dataset(headers, rows, lines, est_label, out_data,
                         Path(outcomes).name if outcomes is not None else None,
                         method, confidence_scale)


def build_dataset(headers: list[str], rows: list[dict[str, str]], lines: list[int],
                  est_label: str,
                  out_data: tuple[list[str], list[dict[str, str]], list[int]] | None,
                  out_label: str | None, method: str = "auto",
                  confidence_scale: str = "auto") -> Dataset:
    cols = _resolve(headers)
    warn = _Warn()
    for need in ("impact", "confidence"):
        if need not in cols:
            raise InputError(f"{est_label}: no '{need}' column (found: {', '.join(headers)})")
    if method == "auto":
        method = "rice" if "reach" in cols else "ice"
    effort_col = cols.get("effort") if method == "rice" else cols.get("ease")
    scale = detect_confidence_scale([r.get(cols["confidence"], "") for r in rows],
                                    confidence_scale)

    forecasts: list[Forecast] = []
    seen: set[str] = set()
    for i, (row, line) in enumerate(zip(rows, lines, strict=True)):
        def cell(key: str, row: dict[str, str] = row) -> str:
            col = cols.get(key)
            return row.get(col, "").strip() if col else ""

        fid = cell("id") or f"row-{i + 1}"
        if fid in seen:
            warn(f"{est_label}:{line}: duplicate id {fid}, kept the first")
            continue
        try:
            impact = parse_impact(cell("impact"))
            conf = parse_confidence(cell("confidence"), scale)
            reach = parse_number(cell("reach")) if method == "rice" else None
            effort = parse_number(row.get(effort_col, "")) if effort_col else None
        except ValueError as exc:
            warn(f"{est_label}:{line}: unreadable value {str(exc)!r} in {fid}, skipped")
            continue
        if impact is None or conf is None:
            warn(f"{est_label}:{line}: {fid} has no impact or confidence, skipped")
            continue
        if impact < 0 or (reach is not None and reach < 0) or (effort is not None and effort < 0):
            warn(f"{est_label}:{line}: negative value in {fid}, skipped")
            continue
        seen.add(fid)
        f = Forecast(id=fid[:80], name=cell("name")[:160], pm=cell("pm")[:60],
                     team=cell("team")[:60], period=cell("period")[:40], reach=reach,
                     impact=impact, confidence=conf, effort=effort, notes=cell("notes")[:300],
                     line=line)
        # A combined file may already carry the actuals.
        _apply_outcome(f, row, cols, est_label, line, warn)
        forecasts.append(f)

    if out_data is not None:
        o_headers, o_rows, o_lines = out_data
        o_cols = _resolve(o_headers, outcome_file=True)
        label = out_label or "outcomes"
        if "id" not in o_cols or "id" not in cols:
            raise InputError(f"{label}: both files need an 'id' column to be joined")
        if not ({"actual_impact", "hit"} & set(o_cols)):
            raise InputError(f"{label}: no 'actual_impact' or 'hit' column "
                             f"(found: {', '.join(o_headers)})")
        by_id = {f.id: f for f in forecasts}
        matched: set[str] = set()
        for row, line in zip(o_rows, o_lines, strict=True):
            fid = row.get(o_cols["id"], "").strip()[:80]
            f = by_id.get(fid)
            if f is None:
                warn(f"{label}:{line}: outcome for unknown id {fid or '(blank)'}, ignored")
                continue
            if fid in matched:
                warn(f"{label}:{line}: second outcome for {fid}, kept the first")
                continue
            matched.add(fid)
            _apply_outcome(f, row, o_cols, label, line, warn)
            note = row.get(o_cols.get("notes", ""), "").strip()
            if note:
                f.notes = note[:300]

    sources = [est_label] + ([out_label] if out_label else [])
    return Dataset(forecasts=forecasts, method=method, sources=sources, warnings=warn.final(),
                   confidence_scale=scale)


def _apply_outcome(f: Forecast, row: dict[str, str], cols: dict[str, str], label: str,
                   line: int, warn: _Warn) -> None:
    def cell(key: str) -> str:
        col = cols.get(key)
        return row.get(col, "").strip() if col else ""

    try:
        a_impact = parse_impact(cell("actual_impact"))
        a_reach = parse_number(cell("actual_reach"))
        a_effort = parse_number(cell("actual_effort"))
        hit = parse_bool(cell("hit"))
    except ValueError as exc:
        warn(f"{label}:{line}: unreadable outcome {str(exc)!r} for {f.id}, ignored")
        return
    if any(v is not None and v < 0 for v in (a_impact, a_reach, a_effort)):
        warn(f"{label}:{line}: negative outcome for {f.id}, ignored")
        return
    if a_impact is not None:
        f.actual_impact = a_impact
    if a_reach is not None:
        f.actual_reach = a_reach
    if a_effort is not None:
        f.actual_effort = a_effort
    if hit is not None:
        f.hit_override = hit


def anonymize(dataset: Dataset) -> dict[str, str]:
    """Replace PM names with 'PM A', 'PM B'... in order of first appearance."""
    mapping: dict[str, str] = {}
    for f in dataset.forecasts:
        if f.pm and f.pm not in mapping:
            k = len(mapping)
            letters = ""
            while True:
                letters = chr(65 + k % 26) + letters
                k = k // 26 - 1
                if k < 0:
                    break
            mapping[f.pm] = f"PM {letters}"
    for f in dataset.forecasts:
        if f.pm:
            f.pm = mapping[f.pm]
    return mapping
