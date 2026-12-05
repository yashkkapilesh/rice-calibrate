import json

import pytest

from rice_calibrate import llm
from rice_calibrate.cli import main
from rice_calibrate.engine import analyze
from rice_calibrate.load import load

from helpers import EXAMPLES, write


def test_demo_runs(capsys):
    assert main(["--demo", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Your team overestimates impact by 1.7×" in out


def test_gates(capsys):
    assert main(["--demo", "-q", "--max-brier", "0.3"]) == 1
    assert "gate failed: Brier score 0.520 > 0.3" in capsys.readouterr().err
    assert main(["--demo", "-q", "--max-impact-bias", "1.5"]) == 1
    assert main(["--demo", "-q", "--max-brier", "0.6", "--max-impact-bias", "2"]) == 0


def test_usage_errors(tmp_path, capsys):
    assert main([]) == 2
    assert main([str(tmp_path / "nope.csv")]) == 2
    assert main(["--demo", "--tolerance", "0"]) == 2
    bad = write(tmp_path, "bad.csv", "id,foo\n1,2\n")
    assert main([str(bad)]) == 2
    assert "no 'impact' column" in capsys.readouterr().err


def test_out_dir_and_formats(tmp_path, capsys):
    out = tmp_path / "out"
    assert main([str(EXAMPLES / "estimates.csv"), str(EXAMPLES / "outcomes.csv"), "-q",
                 "--out-dir", str(out)]) == 0
    names = sorted(p.name for p in out.iterdir())
    assert names == ["calibration.badge.md", "calibration.html", "calibration.json",
                     "calibration.md", "calibration.svg", "calibration.txt"]
    assert main(["--demo", "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["overall"]["forecasts"] == 47
    target = tmp_path / "r.html"
    assert main(["--demo", "-f", "html", "-o", str(target)]) == 0
    assert target.read_text().startswith("<!DOCTYPE html>")


def test_summary_and_name(tmp_path):
    summary = tmp_path / "summary.md"
    assert main(["--demo", "-q", "--summary", str(summary), "--name", "Growth  org"]) == 0
    assert summary.read_text().startswith("# Growth org overestimates impact by 1.7×")


def test_anonymize(capsys):
    assert main(["--demo", "--anonymize", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Marcus" not in out and "PM A" in out


def test_viewer_written(tmp_path):
    target = tmp_path / "viewer.html"
    assert main(["--viewer", str(target), "-q"]) == 0
    html = target.read_text()
    assert "script-src 'unsafe-inline'" in html and "window.RICE_EXAMPLE" in html
    assert "/*ENGINE*/" not in html and "http://" not in html.replace("http://www.w3.org", "")


def test_llm_sends_aggregates_only(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sent = {}

    def fake(url, headers, body):
        sent.update(url=url, body=body)
        return {"content": [{"type": "text", "text": "- Score impact from past launches.\x07"}]}

    r = analyze(load(EXAMPLES / "estimates.csv", EXAMPLES / "outcomes.csv"))
    llm.apply_llm(r, "auto", transport=fake, notify=lambda _m: None)
    prompt = sent["body"]["messages"][0]["content"]
    assert sent["url"] == "https://api.anthropic.com/v1/messages"
    assert sent["body"]["model"] == llm.DEFAULT_ANTHROPIC_MODEL
    for secret in ("Marcus", "Onboarding checklist", "FB-101", "no measurable change"):
        assert secret not in prompt
    assert "PM A" in prompt
    assert r.llm_commentary == "- Score impact from past launches."
    assert "deterministically" in r.llm_note
    named = llm.build_payload(r, names=True)
    assert named["pms"][0]["name"] == "Marcus"


def test_llm_needs_key_and_https(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    assert llm.detect_provider() is None
    r = analyze(load(EXAMPLES / "estimates.csv", EXAMPLES / "outcomes.csv"))
    with pytest.raises(llm.LLMError, match="needs"):
        llm.apply_llm(r, None)
    with pytest.raises(llm.LLMError, match="non-HTTPS"):
        llm._check_url("http://example.com/v1")
    llm._check_url("http://localhost:11434/api/chat")
    assert main(["--demo", "--llm", "-q"]) == 2
