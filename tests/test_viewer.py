import json
import shutil
import subprocess

import pytest

from rice_calibrate.viewer import build_viewer

from helpers import EXAMPLES, ROOT, example_report

ENGINE = ROOT / "src" / "rice_calibrate" / "viewer" / "engine.js"


def test_viewer_is_self_contained():
    html = build_viewer()
    assert "default-src 'none'" in html
    assert "<script src" not in html and "<link" not in html
    assert "data:font/woff2;base64," in html
    assert html.count("</script>") == 3  # the example data cannot close its script early


def test_committed_viewer_is_up_to_date():
    assert (ROOT / "web" / "index.html").read_text(encoding="utf-8") == build_viewer()


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_js_engine_matches_python():
    script = (
        "const R=require(process.argv[1]);const fs=require('fs');"
        "const r=R.run(fs.readFileSync(process.argv[2],'utf8'),'estimates.csv',"
        "fs.readFileSync(process.argv[3],'utf8'),'outcomes.csv');"
        "console.log(JSON.stringify({title:r.title,context:r.context,overall:r.overall,"
        "pms:r.by_pm,bins:r.bins.filter(b=>b.n),rho:r.rank_correlation,advice:r.advice,"
        "misses:r.misses.map(m=>m.id),pending:r.pending}))"
    )
    out = subprocess.run(["node", "-e", script, str(ENGINE), str(EXAMPLES / "estimates.csv"),
                          str(EXAMPLES / "outcomes.csv")], capture_output=True, text=True,
                         check=True, timeout=60)
    js = json.loads(out.stdout)
    py = example_report()
    assert js["title"] == py.title and js["context"] == py.context
    assert [list(a) for a in py.advice] == js["advice"]
    assert js["misses"] == [f.id for f in py.misses] and js["pending"] == py.pending
    assert js["rho"] == pytest.approx(py.rank_correlation, abs=1e-9)
    for key in ("brier", "hit_rate", "mean_confidence", "impact_bias", "reach_bias",
                "effort_overrun", "score_inflation"):
        assert js["overall"][key] == pytest.approx(getattr(py.overall, key), abs=1e-9), key
    assert [p["name"] for p in js["pms"]] == [g.name for g in py.by_pm]
    assert [p["verdict"] for p in js["pms"]] == [g.verdict for g in py.by_pm]
    assert [(b["n"], b["hits"]) for b in js["bins"]] == [(b.n, b.hits) for b in py.bins if b.n]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_viewer_blocks_stale_exports_and_recovers():
    subprocess.run(["node", str(ROOT / "tests" / "viewer_state.cjs"), str(ROOT)],
                   check=True, capture_output=True, text=True, timeout=60)
