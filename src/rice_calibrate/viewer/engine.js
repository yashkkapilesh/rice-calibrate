/* rice-calibrate engine for the offline viewer. A line-by-line port of load.py and engine.py:
 * the same CSVs give the same numbers as the CLI (a test checks this against the Python output).
 * Classic script (no modules) so the viewer works from file://. Exposes `RiceCalibrate`. */
(function (root) {
  "use strict";

  var MAX_ROWS = 20000;
  var MAX_WARNINGS = 50;
  var ALIASES = {
    id: ["id", "key", "initiative_id", "ticket", "issue", "ref", "issue_key"],
    name: ["initiative", "name", "title", "feature", "project", "summary", "bet"],
    pm: ["pm", "owner", "product_manager", "estimator", "author", "estimated_by"],
    team: ["team", "squad", "group", "pod", "area"],
    period: ["quarter", "period", "cycle", "sprint", "date", "planned"],
    reach: ["reach", "est_reach", "estimated_reach", "reach_estimate"],
    impact: ["impact", "est_impact", "estimated_impact", "impact_estimate"],
    confidence: ["confidence", "est_confidence", "conf", "probability", "confidence_pct"],
    effort: ["effort", "est_effort", "estimated_effort", "effort_estimate"],
    ease: ["ease", "est_ease"],
    actual_reach: ["actual_reach", "reach_actual", "observed_reach", "real_reach"],
    actual_impact: ["actual_impact", "impact_actual", "observed_impact", "real_impact"],
    actual_effort: ["actual_effort", "effort_actual", "observed_effort", "real_effort"],
    hit: ["hit", "success", "met", "outcome_met", "achieved", "landed"],
    notes: ["notes", "note", "comment", "comments", "learning", "learnings"]
  };
  var OUTCOME_PLAIN = { reach: "actual_reach", impact: "actual_impact", effort: "actual_effort" };
  var IMPACT_WORDS = { massive: 3, high: 2, medium: 1, low: 0.5, minimal: 0.25, none: 0, zero: 0 };
  var TRUE_WORDS = ["yes", "y", "true", "t", "1", "hit", "met", "success", "achieved"];
  var FALSE_WORDS = ["no", "n", "false", "f", "0", "miss", "missed", "failed", "fail"];
  var SUFFIX = { k: 1e3, m: 1e6, b: 1e9 };
  var REACH_FLOOR = 1, EFFORT_FLOOR = 0.1, CALIBRATED_BAND = 0.1, BIAS_BAND = 1.25;
  var DEFAULT_FLOOR = { rice: 0.25, ice: 1 };

  function InputError(msg) { this.name = "InputError"; this.message = msg; }
  InputError.prototype = Object.create(Error.prototype);

  function normHeader(h) {
    return String(h).trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  }

  function strictFloat(s) {
    if (!/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) throw new Error(s);
    var v = parseFloat(s);
    if (!isFinite(v)) throw new Error(s);
    return v;
  }

  function parseNumber(raw) {
    var s = String(raw).trim().toLowerCase().replace(/,/g, "").replace(/\$/g, "").replace(/_/g, "").trim();
    if (!s) return null;
    var mult = 1;
    var last = s.charAt(s.length - 1);
    if (SUFFIX[last]) { mult = SUFFIX[last]; s = s.slice(0, -1).trim(); }
    if (s.charAt(s.length - 1) === "%") s = s.slice(0, -1).trim();
    return strictFloat(s) * mult;
  }

  function parseImpact(raw) {
    var w = String(raw).trim().toLowerCase();
    if (Object.prototype.hasOwnProperty.call(IMPACT_WORDS, w)) return IMPACT_WORDS[w];
    return parseNumber(raw);
  }

  function parseBool(raw) {
    var s = String(raw).trim().toLowerCase();
    if (!s) return null;
    if (TRUE_WORDS.indexOf(s) >= 0) return true;
    if (FALSE_WORDS.indexOf(s) >= 0) return false;
    throw new Error(raw);
  }

  function detectScale(values, explicit) {
    if (explicit && explicit !== "auto") return explicit;
    var nums = [];
    for (var i = 0; i < values.length; i++) {
      var s = String(values[i]).trim();
      if (!s) continue;
      if (s.charAt(s.length - 1) === "%") return "percent";
      try { nums.push(strictFloat(s)); } catch (e) { /* skip */ }
    }
    if (!nums.length) return "percent";
    var top = Math.max.apply(null, nums);
    if (top <= 1) return "unit";
    if (top <= 10) return "ten";
    return "percent";
  }

  function parseConfidence(raw, scale) {
    var s = String(raw).trim();
    if (!s) return null;
    var v;
    if (s.charAt(s.length - 1) === "%") v = strictFloat(s.slice(0, -1)) / 100;
    else {
      v = strictFloat(s);
      v = scale === "percent" ? v / 100 : scale === "ten" ? v / 10 : v;
    }
    if (!(v >= 0 && v <= 1)) throw new Error(raw);
    return v;
  }

  /* RFC 4180 CSV parser with delimiter sniffing (comma, semicolon or tab). */
  function parseCsvText(text, label) {
    text = String(text).replace(/^﻿/, "");
    var sample = text.slice(0, 4096);
    var count = function (c) { return sample.split(c).length - 1; };
    var delim = ",";
    if (count(";") > count(",") && count(";") > count("\t")) delim = ";";
    else if (count("\t") > count(",")) delim = "\t";
    var records = [], row = [], field = "", inQ = false, line = 1, rowLine = 1, i = 0, c;
    var lines = [];
    function endRow() {
      row.push(field); field = "";
      records.push(row); lines.push(line); row = [];
    }
    for (i = 0; i < text.length; i++) {
      c = text.charAt(i);
      if (inQ) {
        if (c === '"') {
          if (text.charAt(i + 1) === '"') { field += '"'; i++; } else inQ = false;
        } else { if (c === "\n") line++; field += c; }
      } else if (c === '"') inQ = true;
      else if (c === delim) { row.push(field); field = ""; }
      else if (c === "\r") { /* ignore */ }
      else if (c === "\n") { endRow(); line++; rowLine = line; }
      else field += c;
    }
    if (field !== "" || row.length) endRow();
    if (!records.length) throw new InputError(label + ": empty file");
    var headers = records[0].map(normHeader);
    var rows = [], outLines = [];
    for (var r = 1; r < records.length; r++) {
      var rec = records[r];
      if (!rec.some(function (x) { return x.trim(); })) continue;
      if (rows.length >= MAX_ROWS) throw new InputError(label + ": more than " + MAX_ROWS + " rows");
      var obj = {};
      for (var k = 0; k < headers.length; k++) if (headers[k]) obj[headers[k]] = k < rec.length ? rec[k] : "";
      rows.push(obj); outLines.push(lines[r]);
    }
    void rowLine;
    return { headers: headers, rows: rows, lines: outLines };
  }

  function resolveCols(headers, outcomeFile) {
    var found = {};
    Object.keys(ALIASES).forEach(function (canon) {
      var names = ALIASES[canon];
      for (var i = 0; i < names.length; i++) {
        if (headers.indexOf(names[i]) >= 0) { found[canon] = names[i]; break; }
      }
    });
    if (outcomeFile) {
      Object.keys(OUTCOME_PLAIN).forEach(function (plain) {
        var actual = OUTCOME_PLAIN[plain];
        if (!(actual in found) && (plain in found)) { found[actual] = found[plain]; delete found[plain]; }
        else delete found[plain];
      });
      ["confidence", "ease", "pm", "team", "period", "name"].forEach(function (k) { delete found[k]; });
    }
    return found;
  }

  function Warn() { this.items = []; this.dropped = 0; }
  Warn.prototype.add = function (m) { if (this.items.length < MAX_WARNINGS) this.items.push(m); else this.dropped++; };
  Warn.prototype.final = function () {
    return this.dropped ? this.items.concat(["... and " + this.dropped + " more warnings"]) : this.items;
  };

  function applyOutcome(f, row, cols, label, line, warn) {
    function cell(k) { var c = cols[k]; return c ? String(row[c] || "").trim() : ""; }
    var ai, ar, ae, hit;
    try {
      ai = parseImpact(cell("actual_impact")); ar = parseNumber(cell("actual_reach"));
      ae = parseNumber(cell("actual_effort")); hit = parseBool(cell("hit"));
    } catch (e) { warn.add(label + ":" + line + ": unreadable outcome '" + e.message + "' for " + f.id + ", ignored"); return; }
    if ([ai, ar, ae].some(function (v) { return v !== null && v < 0; })) {
      warn.add(label + ":" + line + ": negative outcome for " + f.id + ", ignored"); return;
    }
    if (ai !== null) f.actual_impact = ai;
    if (ar !== null) f.actual_reach = ar;
    if (ae !== null) f.actual_effort = ae;
    if (hit !== null) f.hit_override = hit;
  }

  function buildDataset(est, estLabel, out, outLabel, method, confScale) {
    var cols = resolveCols(est.headers, false);
    var warn = new Warn();
    ["impact", "confidence"].forEach(function (need) {
      if (!(need in cols)) throw new InputError(estLabel + ": no '" + need + "' column (found: " + est.headers.join(", ") + ")");
    });
    method = method && method !== "auto" ? method : ("reach" in cols ? "rice" : "ice");
    var effortCol = method === "rice" ? cols.effort : cols.ease;
    var scale = detectScale(est.rows.map(function (r) { return r[cols.confidence] || ""; }), confScale);
    var forecasts = [], seen = {};
    est.rows.forEach(function (row, i) {
      var line = est.lines[i];
      function cell(k) { var c = cols[k]; return c ? String(row[c] || "").trim() : ""; }
      var fid = cell("id") || "row-" + (i + 1);
      if (seen[fid]) { warn.add(estLabel + ":" + line + ": duplicate id " + fid + ", kept the first"); return; }
      var impact, conf, reach, effort;
      try {
        impact = parseImpact(cell("impact")); conf = parseConfidence(cell("confidence"), scale);
        reach = method === "rice" ? parseNumber(cell("reach")) : null;
        effort = effortCol ? parseNumber(row[effortCol] || "") : null;
      } catch (e) { warn.add(estLabel + ":" + line + ": unreadable value '" + e.message + "' in " + fid + ", skipped"); return; }
      if (impact === null || conf === null) { warn.add(estLabel + ":" + line + ": " + fid + " has no impact or confidence, skipped"); return; }
      if (impact < 0 || (reach !== null && reach < 0) || (effort !== null && effort < 0)) {
        warn.add(estLabel + ":" + line + ": negative value in " + fid + ", skipped"); return;
      }
      seen[fid] = true;
      var f = { id: fid.slice(0, 80), name: cell("name").slice(0, 160), pm: cell("pm").slice(0, 60),
        team: cell("team").slice(0, 60), period: cell("period").slice(0, 40), reach: reach, impact: impact,
        confidence: conf, effort: effort, actual_reach: null, actual_impact: null, actual_effort: null,
        hit_override: null, notes: cell("notes").slice(0, 300), line: line };
      applyOutcome(f, row, cols, estLabel, line, warn);
      forecasts.push(f);
    });
    if (out) {
      var oc = resolveCols(out.headers, true);
      if (!("id" in oc) || !("id" in cols)) throw new InputError(outLabel + ": both files need an 'id' column to be joined");
      if (!("actual_impact" in oc) && !("hit" in oc)) throw new InputError(outLabel + ": no 'actual_impact' or 'hit' column (found: " + out.headers.join(", ") + ")");
      var byId = {}, matched = {};
      forecasts.forEach(function (f) { byId[f.id] = f; });
      out.rows.forEach(function (row, i) {
        var line = out.lines[i];
        var fid = String(row[oc.id] || "").trim().slice(0, 80);
        var f = byId[fid];
        if (!f) { warn.add(outLabel + ":" + line + ": outcome for unknown id " + (fid || "(blank)") + ", ignored"); return; }
        if (matched[fid]) { warn.add(outLabel + ":" + line + ": second outcome for " + fid + ", kept the first"); return; }
        matched[fid] = true;
        applyOutcome(f, row, oc, outLabel, line, warn);
        var note = oc.notes ? String(row[oc.notes] || "").trim() : "";
        if (note) f.notes = note.slice(0, 300);
      });
    }
    return { forecasts: forecasts, method: method, sources: [estLabel].concat(outLabel ? [outLabel] : []),
      warnings: warn.final(), confidence_scale: scale };
  }

  /* ------------------------------------------------------------------ engine */

  function geomean(v) {
    if (!v.length) return null;
    var s = 0; for (var i = 0; i < v.length; i++) s += Math.log(v[i]);
    return Math.exp(s / v.length);
  }

  function wilson(hits, n) {
    var z = 1.959964;
    if (n === 0) return [0, 1];
    var p = hits / n, d = 1 + z * z / n;
    var c = (p + z * z / (2 * n)) / d;
    var h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
    return [Math.max(0, c - h), Math.min(1, c + h)];
  }

  function ranks(values) {
    var order = values.map(function (_, i) { return i; }).sort(function (a, b) { return values[a] - values[b] || a - b; });
    var out = new Array(values.length), i = 0;
    while (i < order.length) {
      var j = i;
      while (j + 1 < order.length && values[order[j + 1]] === values[order[i]]) j++;
      var avg = (i + j) / 2 + 1;
      for (var k = i; k <= j; k++) out[order[k]] = avg;
      i = j + 1;
    }
    return out;
  }

  function spearman(xs, ys) {
    if (xs.length < 3) return null;
    var rx = ranks(xs), ry = ranks(ys);
    var mx = rx.reduce(function (a, b) { return a + b; }, 0) / rx.length;
    var my = ry.reduce(function (a, b) { return a + b; }, 0) / ry.length;
    var cov = 0, vx = 0, vy = 0;
    for (var i = 0; i < rx.length; i++) { cov += (rx[i] - mx) * (ry[i] - my); vx += Math.pow(rx[i] - mx, 2); vy += Math.pow(ry[i] - my, 2); }
    if (vx === 0 || vy === 0) return null;
    return cov / Math.sqrt(vx * vy);
  }

  function resolve(f, method, opts, floor) {
    f.hit = f.value_ratio = f.impact_ratio = f.reach_ratio = f.effort_ratio = null;
    if (f.actual_impact !== null) {
      f.impact_ratio = Math.max(f.impact, floor) / Math.max(f.actual_impact, floor);
      var promised = f.impact, delivered = f.actual_impact;
      if (method === "rice" && f.reach !== null && f.actual_reach !== null) {
        f.reach_ratio = Math.max(f.reach, REACH_FLOOR) / Math.max(f.actual_reach, REACH_FLOOR);
        promised *= f.reach; delivered *= f.actual_reach;
      }
      f.value_ratio = promised > 0 ? delivered / promised : 1;
      f.hit = delivered >= opts.tolerance * promised;
    }
    if (method === "rice" && f.effort !== null && f.actual_effort !== null) {
      f.effort_ratio = Math.max(f.actual_effort, EFFORT_FLOOR) / Math.max(f.effort, EFFORT_FLOOR);
    }
    if (f.hit_override !== null) f.hit = f.hit_override;
  }

  function scoreOf(f, method, actual) {
    var impact, conf, reach, effort;
    if (actual) {
      impact = f.actual_impact; conf = 1;
      reach = f.actual_reach !== null ? f.actual_reach : f.reach;
      effort = f.actual_effort !== null ? f.actual_effort : f.effort;
    } else { impact = f.impact; conf = f.confidence; reach = f.reach; effort = f.effort; }
    if (impact === null) return null;
    if (method === "rice") {
      if (reach === null) return null;
      return reach * impact * conf / Math.max(effort || 1, EFFORT_FLOOR);
    }
    return impact * conf * (effort !== null ? effort : 1);
  }

  function verdict(g, minN) {
    if (g.n < minN) return "too few forecasts";
    if (g.overconfidence > CALIBRATED_BAND) return "overconfident";
    if (g.overconfidence < -CALIBRATED_BAND) return "underconfident";
    return "well calibrated";
  }

  function groupStats(name, items, opts, team) {
    var g = { name: name, team: team || "", n: items.length, hits: 0, mean_confidence: 0, hit_rate: 0,
      brier: 0, overconfidence: 0, impact_bias: null, reach_bias: null, effort_overrun: null,
      score_inflation: null, verdict: "" };
    if (!items.length) return g;
    var sc = 0, sb = 0, imp = [], rch = [], eff = [], infl = [];
    items.forEach(function (f) {
      if (f.hit) g.hits++;
      sc += f.confidence;
      sb += Math.pow(f.confidence - (f.hit ? 1 : 0), 2);
      if (f.impact_ratio !== null) {
        imp.push(f.impact_ratio);
        infl.push(f.impact_ratio * (f.reach_ratio || 1) * (f.effort_ratio || 1));
      }
      if (f.reach_ratio !== null) rch.push(f.reach_ratio);
      if (f.effort_ratio !== null) eff.push(f.effort_ratio);
    });
    g.mean_confidence = sc / g.n; g.hit_rate = g.hits / g.n; g.brier = sb / g.n;
    g.overconfidence = g.mean_confidence - g.hit_rate;
    g.impact_bias = geomean(imp); g.reach_bias = geomean(rch); g.effort_overrun = geomean(eff);
    g.score_inflation = geomean(infl);
    g.verdict = verdict(g, opts.min_forecasts);
    return g;
  }

  function makeBins(items) {
    var bins = [], sums = [];
    for (var i = 0; i < 10; i++) {
      bins.push({ lo: Math.round(i * 0.1 * 1e4) / 1e4, hi: Math.round((i + 1) * 0.1 * 1e4) / 1e4, n: 0, hits: 0,
        mean_confidence: 0, hit_rate: 0, ci_low: 0, ci_high: 0 });
      sums.push(0);
    }
    items.forEach(function (f) {
      var idx = Math.min(9, Math.floor(f.confidence / 0.1 + 1e-9));
      bins[idx].n++; if (f.hit) bins[idx].hits++; sums[idx] += f.confidence;
    });
    bins.forEach(function (b, i) {
      var lo = Math.round(b.lo * 100), hi = Math.round(b.hi * 100);
      b.label = hi === 100 ? lo + "–" + hi + "%" : lo + "–" + (hi - 1) + "%";
      if (b.n) {
        b.mean_confidence = sums[i] / b.n; b.hit_rate = b.hits / b.n;
        var w = wilson(b.hits, b.n); b.ci_low = w[0]; b.ci_high = w[1];
      }
    });
    return bins;
  }

  function fmtX(r) { return r.toFixed(1) + "×"; }
  function pct(p) { return pyRound(p * 100) + "%"; }
  /* Python's round() rounds half to even; match it for display numbers. */
  function pyRound(x) {
    var r = Math.round(x);
    if (Math.abs(x % 1) === 0.5 && r % 2 !== 0) r -= 1;
    return r;
  }

  function finding(r, opts) {
    var g = r.overall, who, plain = false;
    if (opts.name) who = opts.name;
    else if (r.by_pm.length === 1) { who = "You"; plain = true; }
    else who = "Your team";
    if (g.n === 0) return ["No resolved forecasts yet", "0", "resolved forecasts yet"];
    if (g.impact_bias !== null && (g.impact_bias >= BIAS_BAND || g.impact_bias <= 1 / BIAS_BAND)) {
      var over = g.impact_bias >= 1;
      var x = over ? g.impact_bias : 1 / g.impact_bias;
      var verb = (over ? "overestimate" : "underestimate") + (plain ? "" : "s");
      var hero = fmtX(x);
      return [who + " " + verb + " impact by " + hero, hero, who + " " + verb + " impact"];
    }
    var be = plain ? "are" : "is";
    if (Math.abs(g.overconfidence) > CALIBRATED_BAND) {
      var pts = pyRound(Math.abs(g.overconfidence) * 100);
      var kind = g.overconfidence > 0 ? "overconfident" : "underconfident";
      return [who + " " + be + " " + kind + " by " + pts + " points", pts + " pts", who + " " + be + " " + kind];
    }
    return [who + " " + be + " well calibrated", g.brier.toFixed(2), "Brier score, " + who.toLowerCase() + " " + be + " calibrated"];
  }

  function context(r) {
    var g = r.overall;
    if (g.n === 0) return "None of the forecasts have an outcome yet. Add actual impact (or a hit column) to the outcomes file once initiatives have shipped.";
    var pms = r.by_pm.length;
    var who = pms > 1 ? pms + " PMs" : pms === 1 ? "one PM" : "the team";
    var first = g.n + " shipped forecasts from " + who + ": stated confidence averaged " + pct(g.mean_confidence) +
      ", and " + pct(g.hit_rate) + " delivered what was promised.";
    if (g.score_inflation !== null && g.score_inflation >= BIAS_BAND) return first + " Their RICE scores came out " + fmtX(g.score_inflation) + " too high.";
    if (r.rank_correlation !== null) return first + " The estimated order matched the real order with a rank correlation of " + r.rank_correlation.toFixed(2) + ".";
    return first;
  }

  function advise(r) {
    var g = r.overall, out = [];
    if (g.n === 0) return out;
    if (g.impact_bias !== null && g.impact_bias >= BIAS_BAND) {
      out.push(["Impact comes in " + fmtX(g.impact_bias) + " lower than estimated",
        "Divide impact estimates by " + g.impact_bias.toFixed(1) + " before ranking, or ask for a comparable past launch before anyone scores impact 2 or 3."]);
    } else if (g.impact_bias !== null && g.impact_bias <= 1 / BIAS_BAND) {
      out.push(["Impact comes in " + fmtX(1 / g.impact_bias) + " higher than estimated",
        "Estimates are too modest. Look at what similar launches delivered and score from that, so good bets are not ranked below safe ones."]);
    }
    var high = r.bins.filter(function (b) { return b.lo >= 0.8 && b.n; });
    var nHigh = high.reduce(function (a, b) { return a + b.n; }, 0);
    if (g.overconfidence > CALIBRATED_BAND) {
      var hh = high.reduce(function (a, b) { return a + b.hits; }, 0);
      var detail = nHigh ? "Of the " + nHigh + " forecasts made at 80% or more, " + hh + " landed. " : "";
      out.push(["Confidence runs " + pyRound(g.overconfidence * 100) + " points ahead of results",
        detail + "Default to 50% and go higher only with evidence: a test result, a prior launch or customer data."]);
    } else if (g.overconfidence < -CALIBRATED_BAND) {
      out.push(["Results run " + pyRound(-g.overconfidence * 100) + " points ahead of confidence",
        "You deliver more often than you say. Raise confidence on work similar to what has already landed."]);
    }
    if (g.reach_bias !== null && g.reach_bias >= BIAS_BAND) {
      out.push(["Reach comes in " + fmtX(g.reach_bias) + " lower than estimated",
        "Estimate reach from the funnel step the feature sits on (people who reach that screen per quarter), not from total active users."]);
    }
    if (g.effort_overrun !== null && g.effort_overrun >= BIAS_BAND) {
      out.push(["Work takes " + fmtX(g.effort_overrun) + " the estimated effort",
        "Effort is the RICE denominator, so this alone inflates every score by " + fmtX(g.effort_overrun) + ". Add the overrun to effort before ranking."]);
    }
    if (r.rank_correlation !== null && r.rank_correlation < 0.3) {
      out.push(["The ranking barely predicted the real order",
        "Rank correlation between estimated and actual RICE was " + r.rank_correlation.toFixed(2) + ". Treat close scores as ties and decide between them on strategy, not decimals."]);
    }
    var few = r.by_pm.filter(function (p) { return p.verdict === "too few forecasts"; }).map(function (p) { return p.name; });
    if (few.length) {
      out.push([few.length + " " + (few.length === 1 ? "PM has" : "PMs have") + " too few resolved forecasts to judge",
        few.join(", ") + ": log outcomes for at least " + r.settings.min_forecasts + " shipped initiatives before reading individual results."]);
    }
    if (!out.length) out.push(["Keep doing what you are doing", "Estimates and outcomes agree. Keep logging outcomes every quarter so drift shows up early."]);
    return out;
  }

  function byKey(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  function analyze(ds, opts) {
    opts = Object.assign({ tolerance: 0.8, floor: null, min_forecasts: 3, name: "" }, opts || {});
    var floor = opts.floor !== null && opts.floor !== undefined ? opts.floor : DEFAULT_FLOOR[ds.method];
    ds.forecasts.forEach(function (f) { resolve(f, ds.method, opts, floor); });
    var done = ds.forecasts.filter(function (f) { return f.hit !== null; });
    var overall = groupStats(opts.name || "All forecasts", done, opts);
    var pms = {}, teams = {}, pmTeam = {}, pmOrder = [], teamOrder = [];
    done.forEach(function (f) {
      var p = f.pm || "(no PM)", t = f.team || "(no team)";
      if (!pms[p]) { pms[p] = []; pmOrder.push(p); pmTeam[p] = f.team; }
      if (!teams[t]) { teams[t] = []; teamOrder.push(t); }
      pms[p].push(f); teams[t].push(f);
    });
    var byPm = pmOrder.map(function (k) { return groupStats(k, pms[k], opts, pmTeam[k]); });
    var byTeam = teamOrder.map(function (k) { return groupStats(k, teams[k], opts); });
    byPm.sort(function (a, b) {
      var fa = a.verdict === "too few forecasts" ? 1 : 0, fb = b.verdict === "too few forecasts" ? 1 : 0;
      return fa - fb || b.brier - a.brier || byKey(a.name, b.name);
    });
    byTeam.sort(function (a, b) { return b.brier - a.brier || byKey(a.name, b.name); });
    if (done.every(function (f) { return f.pm === ""; })) byPm = [];
    if (done.every(function (f) { return f.team === ""; })) byTeam = [];
    var bins = makeBins(done), n = done.length, base = overall.hit_rate, rel = 0, res = 0;
    bins.forEach(function (b) { rel += b.n * Math.pow(b.mean_confidence - b.hit_rate, 2); res += b.n * Math.pow(b.hit_rate - base, 2); });
    rel = n ? rel / n : 0; res = n ? res / n : 0;
    var unc = base * (1 - base);
    var xs = [], ys = [];
    done.forEach(function (f) {
      var a = scoreOf(f, ds.method, false), b = scoreOf(f, ds.method, true);
      if (a !== null && b !== null) { xs.push(a); ys.push(b); }
    });
    var misses = done.filter(function (f) { return f.value_ratio !== null; });
    misses.sort(function (a, b) {
      return -Math.abs(Math.log(Math.max(a.value_ratio || 0, 0.01))) + Math.abs(Math.log(Math.max(b.value_ratio || 0, 0.01))) || byKey(a.id, b.id);
    });
    var r = { dataset: ds, overall: overall, by_pm: byPm, by_team: byTeam, bins: bins,
      reliability: rel, resolution: res, uncertainty: unc, skill: unc > 0 ? 1 - overall.brier / unc : null,
      rank_correlation: spearman(xs, ys), pending: ds.forecasts.length - done.length, misses: misses.slice(0, 8),
      settings: { tolerance: opts.tolerance, floor: floor, min_forecasts: opts.min_forecasts, method: ds.method,
        confidence_scale: ds.confidence_scale, name: opts.name } };
    var fd = finding(r, opts);
    r.title = fd[0]; r.hero = fd[1]; r.tail = fd[2];
    r.context = context(r);
    r.advice = advise(r);
    return r;
  }

  function run(estText, estLabel, outText, outLabel, opts) {
    opts = opts || {};
    var est = parseCsvText(estText, estLabel);
    var out = outText ? parseCsvText(outText, outLabel) : null;
    var ds = buildDataset(est, estLabel, out, outText ? outLabel : null, opts.method || "auto", opts.confidence_scale || "auto");
    return analyze(ds, opts);
  }

  var api = { parseCsvText: parseCsvText, buildDataset: buildDataset, analyze: analyze, run: run,
    parseNumber: parseNumber, parseConfidence: parseConfidence, detectScale: detectScale,
    InputError: InputError, pct: pct, fmtX: fmtX };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RiceCalibrate = api;
})(typeof self !== "undefined" ? self : this);
