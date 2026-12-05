/* rice-calibrate viewer UI. Builds every node with textContent / createElementNS, never
 * innerHTML, so nothing from a CSV can inject markup. */
(function () {
  "use strict";
  var R = window.RiceCalibrate;
  var EX = window.RICE_EXAMPLE;
  var SVGNS = "http://www.w3.org/2000/svg";
  var state = { est: null, estName: "", out: null, outName: "", example: true, report: null };
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function sv(tag, attrs, text) {
    var n = document.createElementNS(SVGNS, tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function pct(p) { return R.pct(p); }
  function x1(r) { return r === null || r === undefined ? "n/a" : r.toFixed(1) + "×"; }
  function pts(p) { var v = Math.round(p * 100); return v > 0 ? "+" + v : String(v); }
  function tw(text, size, weight) { return text.length * size * (weight >= 700 ? 0.55 : weight >= 600 ? 0.54 : 0.52); }

  /* ------------------------------------------------------------ diagram (port of diagram.py) */
  function drawPlot(r) {
    var svg = $("plot");
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var P = 400, F = 17, mt = 78, mr = 30, mb = 84, ml = 92, px = ml, py = mt;
    var sx0 = 0, sy0 = 0, sx1 = P + ml + mr, sy1 = P + mt + mb;
    svg.setAttribute("viewBox", "0 0 " + sx1 + " " + sy1);
    svg.setAttribute("font-size", F);
    var X = function (v) { return px + v * P; }, Y = function (v) { return py + P - v * P; };
    svg.appendChild(sv("rect", { "class": "sheetbg", x: 0, y: 0, width: sx1, height: sy1 }));
    var minor = P / 50, dmin = "", dmaj = "", k;
    for (k = Math.ceil(-px / minor); k <= Math.floor((sx1 - px) / minor); k++) {
      var gx = (px + k * minor).toFixed(1), seg = "M" + gx + " 0V" + sy1;
      if (k % 5 === 0) dmaj += seg; else dmin += seg;
    }
    for (k = Math.ceil(-py / minor); k <= Math.floor((sy1 - py) / minor); k++) {
      var gy = (py + k * minor).toFixed(1), seg2 = "M0 " + gy + "H" + sx1;
      if (k % 5 === 0) dmaj += seg2; else dmin += seg2;
    }
    svg.appendChild(sv("path", { "class": "gmin", d: dmin }));
    svg.appendChild(sv("path", { "class": "gmaj", d: dmaj }));
    svg.appendChild(sv("path", { "class": "over", d: "M" + X(0) + " " + Y(0) + "L" + X(1) + " " + Y(0) + "L" + X(1) + " " + Y(1) + "Z" }));
    var hatch = "", step = P / 20;
    for (var i = 1; i < 40; i++) {
      var c = i * step, s = c <= P ? [c, 0] : [P, c - P];
      hatch += "M" + (px + s[0]).toFixed(1) + " " + (py + P - s[1]).toFixed(1) + "L" + (px + c / 2).toFixed(1) + " " + (py + P - c / 2).toFixed(1);
    }
    svg.appendChild(sv("path", { "class": "hatch", d: hatch }));
    svg.appendChild(sv("path", { "class": "ax", d: "M" + X(0) + " " + Y(1) + "V" + Y(0) + "H" + X(1) }));
    for (var v = 0; v <= 100; v += 20) {
      svg.appendChild(sv("text", { "class": "tick", x: X(v / 100), y: Y(0) + F * 1.5, "text-anchor": "middle" }, v + "%"));
      svg.appendChild(sv("text", { "class": "tick", x: X(0) - 10, y: Y(v / 100) + F * 0.35, "text-anchor": "end" }, v + "%"));
    }
    svg.appendChild(sv("text", { "class": "axt", x: X(0.5), y: Y(0) + F * 3.1, "text-anchor": "middle" }, "Stated confidence"));
    var yx = X(0) - ml + F * 1.1, yy = Y(0.5);
    svg.appendChild(sv("text", { "class": "axt", x: yx, y: yy, "text-anchor": "middle", transform: "rotate(-90 " + yx + " " + yy + ")" }, "Share that delivered"));
    svg.appendChild(sv("path", { "class": "diag", d: "M" + X(0) + " " + Y(0) + "L" + X(1) + " " + Y(1) }));
    var lx = X(0.3) - F * 0.45, ly = Y(0.3) - F * 0.45;
    svg.appendChild(sv("text", { "class": "diagl", x: lx, y: ly, "text-anchor": "middle", transform: "rotate(-45 " + lx + " " + ly + ")" }, "Perfect calibration"));
    svg.appendChild(sv("text", { "class": "overl", x: X(0.24), y: Y(0.04) }, "Overconfident"));
    svg.appendChild(sv("text", { "class": "underl", x: X(0.03), y: Y(0.96) + F * 0.4 }, "Underconfident"));
    var taken = [[X(0.24), Y(0.04) - F, X(0.24) + tw("Overconfident", F, 700), Y(0.04) + 4],
      [X(0.03), Y(0.96) - F * 0.6, X(0.03) + tw("Underconfident", F, 700), Y(0.96) + F * 0.6]];
    var bins = r.bins.filter(function (b) { return b.n; });
    if (bins.length) {
      var top = Math.max.apply(null, bins.map(function (b) { return b.n; }));
      if (bins.length > 1) svg.appendChild(sv("polyline", { "class": "curve", points: bins.map(function (b) { return X(b.mean_confidence).toFixed(1) + "," + Y(b.hit_rate).toFixed(1); }).join(" ") }));
      bins.forEach(function (b) {
        var cx = X(b.mean_confidence);
        svg.appendChild(sv("path", { "class": "ci", d: "M" + cx + " " + Y(b.ci_low) + "V" + Y(b.ci_high) + "M" + (cx - 6) + " " + Y(b.ci_low) + "h12M" + (cx - 6) + " " + Y(b.ci_high) + "h12" }));
        taken.push([cx - 6, Y(b.ci_high), cx + 6, Y(b.ci_low)]);
      });
      bins.forEach(function (b) {
        var cx = X(b.mean_confidence), cy = Y(b.hit_rate), rr = 6 + 9 * Math.sqrt(b.n / top);
        svg.appendChild(sv("circle", { "class": "bin", cx: cx, cy: cy, r: rr }));
        taken.push([cx - rr, cy - rr, cx + rr, cy + rr]);
      });
      r.by_pm.forEach(function (g) {
        if (g.verdict !== "too few forecasts") { var mx = X(g.mean_confidence), my = Y(g.hit_rate); taken.push([mx - 7, my - 7, mx + 7, my + 7]); }
      });
      bins.forEach(function (b) {
        var cx = X(b.mean_confidence), cy = Y(b.hit_rate), rr = 6 + 9 * Math.sqrt(b.n / top);
        var t = b.hits + " of " + b.n, w = tw(t, F, 600), chosen = null;
        var opts = [[cx + rr + 8, cy + F * 0.35, "start", cx + rr + 8], [cx - rr - 8, cy + F * 0.35, "end", cx - rr - 8 - w],
          [cx, cy - rr - 8, "middle", cx - w / 2], [cx, cy + rr + F, "middle", cx - w / 2]];
        for (var q = 0; q < opts.length && !chosen; q++) {
          var o = opts[q], rc = [o[3], o[1] - F * 0.85, o[3] + w, o[1] + F * 0.15];
          if (rc[0] < 4 || rc[2] > sx1 - 4) continue;
          if (taken.some(function (tk) { return !(rc[2] < tk[0] || rc[0] > tk[2] || rc[3] < tk[1] || rc[1] > tk[3]); })) continue;
          chosen = [o, rc];
        }
        if (!chosen) { var o2 = cx + rr + 8 + w <= sx1 - 4 ? opts[0] : opts[1]; chosen = [o2, [o2[3], o2[1] - F * 0.85, o2[3] + w, o2[1]]]; }
        svg.appendChild(sv("text", { "class": "binl", x: chosen[0][0], y: chosen[0][1], "text-anchor": chosen[0][2] }, t));
        taken.push(chosen[1]);
      });
    }
    var items = [];
    r.by_pm.forEach(function (g) {
      if (g.verdict === "too few forecasts") return;
      var mx = X(g.mean_confidence), my = Y(g.hit_rate), s = 5.5;
      svg.appendChild(sv("path", { "class": "pm", d: "M" + mx + " " + (my - s) + "L" + (mx + s) + " " + my + "L" + mx + " " + (my + s) + "L" + (mx - s) + " " + my + "Z" }));
      items.push([mx, my, g.name.length > 14 ? g.name.slice(0, 13) + "…" : g.name]);
    });
    items.sort(function (a, b) { return a[1] - b[1] || a[0] - b[0]; });
    var h = F * 1.15, box = [4, 4, sx1 - 4, Y(0) + 6];
    items.forEach(function (it) {
      var mx = it[0], my = it[1], text = it[2], w = tw(text, F, 500) + 2, placed = null;
      var dys = [0, -h * 0.9, h * 0.9, -h * 1.8, h * 1.8, -h * 2.7, h * 2.7, -h * 3.6];
      for (var a = 0; a < dys.length && !placed; a++) {
        for (var side = 0; side < 2 && !placed; side++) {
          var lx2 = side === 0 ? mx + 9 : mx - 9 - w, ly2 = my + F * 0.35 + dys[a];
          var rc = [lx2, ly2 - F * 0.85, lx2 + w, ly2 + F * 0.25];
          if (rc[0] < box[0] || rc[2] > box[2] || rc[1] < box[1] || rc[3] > box[3]) continue;
          var hit = taken.some(function (t) { return !(rc[2] < t[0] || rc[0] > t[2] || rc[3] < t[1] || rc[1] > t[3]); });
          if (hit) continue;
          placed = [lx2, ly2, dys[a] !== 0]; taken.push(rc);
        }
      }
      if (!placed) placed = [mx + 9 + w <= box[2] ? mx + 9 : mx - 9 - w, my + F * 0.35, false];
      if (placed[2]) {
        var ex = Math.abs(placed[0] - mx) < Math.abs(placed[0] + w - mx) ? placed[0] : placed[0] + w;
        svg.appendChild(sv("path", { "class": "lead", d: "M" + mx + " " + my + "L" + ex + " " + (placed[1] - F * 0.35) }));
      }
      svg.appendChild(sv("text", { "class": "pml", x: placed[0], y: placed[1] }, text));
    });
    var ky = py - F * 1.6;
    svg.appendChild(sv("circle", { "class": "bin", cx: X(0) + 7, cy: ky - F * 0.32, r: 7 }));
    svg.appendChild(sv("text", { "class": "binl2", x: X(0) + 20, y: ky }, "Confidence bin, sized by count, with 95% interval"));
    if (items.length) {
      var ky2 = ky - F * 1.5, cy2 = ky2 - F * 0.32;
      svg.appendChild(sv("path", { "class": "pm", d: "M" + (X(0) + 7) + " " + (cy2 - 5.5) + "l5.5 5.5l-5.5 5.5l-5.5 -5.5Z" }));
      svg.appendChild(sv("text", { "class": "binl2", x: X(0) + 20, y: ky2 }, "One PM: average confidence and share delivered"));
    }
    svg.setAttribute("aria-label", "Reliability diagram: " + bins.map(function (b) { return b.label + ": " + b.hits + " of " + b.n + " delivered"; }).join("; "));
  }

  /* ------------------------------------------------------------ page */
  var VCLASS = { "overconfident": "v-over", "underconfident": "v-under", "well calibrated": "v-ok", "too few forecasts": "v-few" };

  function row(cells) {
    var tr = el("tr");
    cells.forEach(function (c) {
      var td = el(c.th ? "th" : "td", c.cls ? { "class": c.cls } : null, c.text);
      if (c.small) td.appendChild(el("small", null, c.small));
      tr.appendChild(td);
    });
    return tr;
  }

  function render(r) {
    var g = r.overall;
    var t = $("title");
    t.textContent = "";
    var i = r.hero ? r.title.indexOf(r.hero) : -1;
    if (i >= 0) {
      t.appendChild(document.createTextNode(r.title.slice(0, i)));
      t.appendChild(el("span", { "class": "hero" }, r.hero));
      t.appendChild(document.createTextNode(r.title.slice(i + r.hero.length)));
    } else t.textContent = r.title;
    document.title = r.title + ": rice-calibrate";
    $("context").textContent = r.context + (r.pending ? " " + r.pending + (r.pending === 1 ? " forecast is" : " forecasts are") + " still waiting for an outcome and not counted." : "");
    var figs = $("figs");
    figs.textContent = "";
    [[pct(g.hit_rate), "delivered, at " + pct(g.mean_confidence) + " stated confidence"],
      [g.brier.toFixed(2), "Brier score (0 is perfect, 0.25 is a coin flip)"],
      [x1(g.score_inflation), "RICE score inflation"],
      [r.rank_correlation === null ? "n/a" : r.rank_correlation.toFixed(2), "rank correlation, estimated vs actual"]].forEach(function (f) {
      var d = el("div"); d.appendChild(el("dt", null, f[1])); d.appendChild(el("dd", null, f[0])); figs.appendChild(d);
    });
    $("sheet").hidden = g.n === 0;
    if (g.n) drawPlot(r);
    var bins = r.bins.filter(function (b) { return b.n; });
    var worst = bins.slice().sort(function (a, b) { return (b.mean_confidence - b.hit_rate) - (a.mean_confidence - a.hit_rate); })[0];
    $("caption").textContent = worst && worst.mean_confidence - worst.hit_rate > 0.1 ?
      "Forecasts made at " + worst.label + " confidence delivered " + worst.hits + " times out of " + worst.n + ". Dots under the dashed line said more than happened." :
      "Dots on the dashed line mean stated confidence matched what happened.";
    var adv = $("advice"); adv.textContent = "";
    r.advice.forEach(function (a) { var li = el("li"); li.appendChild(el("h3", null, a[0])); li.appendChild(el("p", null, a[1])); adv.appendChild(li); });
    var pt = $("pmTable"); pt.textContent = "";
    var head = el("thead");
    head.appendChild(row(["Name", "Forecasts", "Said", "Delivered", "Gap", "Brier", "Impact", "Reach", "Effort", "Verdict"].map(function (h, k) {
      return { th: true, text: h, cls: k > 0 && k < 9 ? "num" : "" };
    })));
    pt.appendChild(head);
    var body = el("tbody");
    r.by_pm.forEach(function (p) {
      body.appendChild(row([{ text: p.name, cls: "name", small: p.team }, { text: String(p.n), cls: "num" },
        { text: pct(p.mean_confidence), cls: "num" }, { text: pct(p.hit_rate), cls: "num" },
        { text: pts(p.overconfidence), cls: "num" }, { text: p.brier.toFixed(2), cls: "num" },
        { text: x1(p.impact_bias), cls: "num" }, { text: x1(p.reach_bias), cls: "num" },
        { text: x1(p.effort_overrun), cls: "num" }, { text: p.verdict, cls: VCLASS[p.verdict] || "" }]));
    });
    pt.appendChild(body);
    $("pmSection").hidden = !r.by_pm.length;
    var bt = $("binTable"); bt.textContent = "";
    var bh = el("thead");
    bh.appendChild(row(["Confidence", "Forecasts", "Said", "Delivered", "Share", "Gap (points)", "95% interval"].map(function (h, k) {
      return { th: true, text: h, cls: k ? "num" : "" };
    })));
    bt.appendChild(bh);
    var bb = el("tbody");
    bins.forEach(function (b) {
      bb.appendChild(row([{ text: b.label }, { text: String(b.n), cls: "num" }, { text: pct(b.mean_confidence), cls: "num" },
        { text: String(b.hits), cls: "num" }, { text: pct(b.hit_rate), cls: "num" },
        { text: pts(b.mean_confidence - b.hit_rate), cls: "num" }, { text: pct(b.ci_low) + " to " + pct(b.ci_high), cls: "num" }]));
    });
    bt.appendChild(bb);
    var w = $("warnings"); w.textContent = "";
    r.dataset.warnings.forEach(function (m) { w.appendChild(el("li", null, m)); });
    $("warnSection").hidden = !r.dataset.warnings.length;
  }

  function showError(msg) {
    var e = $("error"); e.textContent = msg; e.hidden = !msg;
    if (msg) {
      state.report = null;
      $("download").disabled = true;
      $("status").textContent = "Results unavailable. Fix the input error to refresh the report.";
    }
  }

  function update() {
    var est = state.example ? EX.estimates : state.est;
    var out = state.example ? EX.outcomes : state.out;
    var estName = state.example ? "estimates.csv" : state.estName;
    var outName = state.example ? "outcomes.csv" : state.outName;
    if (!est) { showError("Add an estimates CSV: the file with a confidence column."); return; }
    var tol = parseFloat($("tolerance").value), minN = parseInt($("minN").value, 10);
    if (!(tol >= 10 && tol <= 150)) { showError("The hit threshold must be between 10% and 150%."); return; }
    if (!(minN >= 1)) minN = 3;
    try {
      var r = R.run(est, estName, out, outName, { tolerance: tol / 100, min_forecasts: minN,
        name: $("name").value.replace(/\s+/g, " ").trim().slice(0, 60) });
      state.report = r;
      showError("");
      render(r);
      $("download").disabled = false;
      $("status").textContent = state.example ? "Example data: a fictional product org's RICE estimates for four quarters" :
        "Your data: " + r.dataset.sources.join(" and ");
      var files = $("files"); files.textContent = "";
      files.appendChild(document.createTextNode("Loaded "));
      files.appendChild(el("b", null, estName));
      if (outName && out) { files.appendChild(document.createTextNode(" and ")); files.appendChild(el("b", null, outName)); }
      files.appendChild(document.createTextNode(state.example ? " (bundled example)." : "."));
    } catch (err) {
      showError("Could not read the files: " + (err && err.message ? err.message : String(err)));
    }
  }

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      if (file.size > 5 * 1024 * 1024) { reject(new Error(file.name + " is larger than 5 MiB")); return; }
      var fr = new FileReader();
      fr.onload = function () { resolve(String(fr.result)); };
      fr.onerror = function () { reject(new Error("could not read " + file.name)); };
      fr.readAsText(file);
    });
  }

  function isEstimates(text) {
    var head = text.split(/\r?\n/, 1)[0].toLowerCase();
    return /confidence|\bconf\b|probability/.test(head);
  }

  function takeFiles(list) {
    var files = Array.prototype.slice.call(list, 0, 2);
    Promise.all(files.map(readFile)).then(function (texts) {
      if (state.example) { state.est = state.out = null; state.estName = state.outName = ""; }
      texts.forEach(function (t, k) {
        if (isEstimates(t)) { state.est = t; state.estName = files[k].name; }
        else { state.out = t; state.outName = files[k].name; }
      });
      state.example = false;
      update();
    }, function (err) { showError(err.message); });
  }

  $("estFile").addEventListener("change", function (ev) {
    var f = ev.target.files[0]; if (!f) return;
    readFile(f).then(function (t) {
      if (state.example) { state.out = null; state.outName = ""; }
      state.est = t; state.estName = f.name; state.example = false; update();
    }, function (err) { showError(err.message); });
  });
  $("outFile").addEventListener("change", function (ev) {
    var f = ev.target.files[0]; if (!f) return;
    readFile(f).then(function (t) {
      if (state.example) { state.est = null; state.estName = ""; }
      state.out = t; state.outName = f.name; state.example = false; update();
    }, function (err) { showError(err.message); });
  });
  $("example").addEventListener("click", function () { state.example = true; update(); });
  ["tolerance", "minN", "name"].forEach(function (id) { $(id).addEventListener("input", update); });
  $("download").addEventListener("click", function () {
    if (!state.report) return;
    var r = state.report;
    var data = { tool: "rice-calibrate", finding: r.title, context: r.context, overall: r.overall,
      by_pm: r.by_pm, by_team: r.by_team, bins: r.bins.filter(function (b) { return b.n; }),
      rank_correlation: r.rank_correlation, advice: r.advice, settings: r.settings };
    var url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    var a = el("a", { href: url, download: "rice-calibrate.json" });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  });
  var drop = $("drop");
  ["dragenter", "dragover"].forEach(function (t) { drop.addEventListener(t, function (ev) { ev.preventDefault(); drop.classList.add("over"); }); });
  ["dragleave", "drop"].forEach(function (t) { drop.addEventListener(t, function (ev) { ev.preventDefault(); drop.classList.remove("over"); }); });
  drop.addEventListener("drop", function (ev) { if (ev.dataTransfer && ev.dataTransfer.files.length) takeFiles(ev.dataTransfer.files); });
  update();
})();
