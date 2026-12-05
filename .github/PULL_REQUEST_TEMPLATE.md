## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] Engine changes are mirrored in `src/rice_calibrate/viewer/engine.js` (the parity test checks this)
- [ ] If outputs changed: regenerated `examples/output/` (`cd examples && rice-calibrate estimates.csv outcomes.csv -q --out-dir output`) and `web/index.html` (`rice-calibrate --viewer web/index.html`)
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
