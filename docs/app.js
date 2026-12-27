const el = (id) => document.getElementById(id);
const canvas = document.querySelector("canvas");
function draw() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    d = Math.min(devicePixelRatio, 2);
  canvas.width = w * d;
  canvas.height = h * d;
  const c = canvas.getContext("2d");
  c.scale(d, d);
  c.lineWidth = 0.85;
  for (let i = 0; i < 105; i++) {
    c.beginPath();
    for (let x = 0; x <= w + 4; x += 4) {
      const u = x / w,
        t = i / 105;
      const peak = (at, b) => Math.exp(-(((u - at) / b) ** 2));
      const y =
        h *
        (0.83 +
          t * 0.36 -
          0.07 * Math.sin(u * 7 + 3 * t) -
          0.045 * Math.cos(u * 14 - t * 6) -
          (w < 730 ? 0.08 : 0.34) *
            (peak(0.03 + t * 0.08, 0.132) + peak(0.97 - t * 0.08, 0.123)) *
            (1 - t));
      c.lineTo(x, y);
    }
    c.strokeStyle = "rgba(36,74,244," + (0.36 + i * 0.004) + ")";
    c.stroke();
  }
}
new ResizeObserver(draw).observe(canvas);
function node(tag, text, cls = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
}
function show(report, name) {
  const { steps, findings, flags, calls } = report;
  if (
    report.schema !== 1 ||
    !Number.isInteger(steps) ||
    !Array.isArray(flags) ||
    !Array.isArray(calls) ||
    !findings?.friction
  )
    throw Error();
  const rows = Object.entries(findings);
  for (const [, v] of rows) {
    if (
      !Number.isFinite(v.probability) ||
      v.probability < 0 ||
      v.probability > 1 ||
      !Array.isArray(v.evidence) ||
      v.evidence.some(
        (e) => !Number.isInteger(e.step) || typeof e.quote !== "string",
      )
    )
      throw Error();
  }
  el("meta").textContent = [
    name,
    steps + " steps",
    calls.length + " model calls",
    flags.length + " flags",
  ].join("  /  ");
  const list = el("list"),
    detail = el("detail");
  list.replaceChildren();
  for (const [key, value] of rows) {
    const title = key.replaceAll("_", " "),
      percent = Math.round(value.probability * 100) + "%";
    const button = node("button", title);
    button.append(node("strong", percent));
    button.onclick = () => {
      for (const other of list.children)
        other.setAttribute("aria-pressed", String(other === button));
      detail.replaceChildren(
        node(
          "div",
          "RAVEN-1   /   " + (flags.includes(key) ? "FLAGGED" : "OBSERVATION"),
          "label",
        ),
        node("h3", title + " · " + percent),
      );
      if (!value.evidence.length)
        detail.append(node("p", "No evidence returned for this signal."));
      for (const e of value.evidence)
        detail.append(
          node("div", "STEP " + String(e.step).padStart(2, "0"), "label"),
          node("blockquote", e.quote),
        );
    };
    list.append(button);
  }
  list.firstChild.click();
}
async function load(file) {
  try {
    if (file?.size > 5000000) throw Error();
    show(
      file
        ? JSON.parse(await file.text())
        : await (await fetch("./oauth.report.json")).json(),
      file?.name || "oauth.json",
    );
  } catch {
    el("meta").textContent =
      "Unable to read report. Use AgentUX JSON under 5 MB.";
  }
}
el("open").onclick = () => el("file").click();
el("file").onchange = (e) => {
  if (e.target.files.length) load(e.target.files[0]);
  e.target.value = "";
};
el("reset").onclick = () => load();
load();

function renderScores(rows) {
  const keys = Object.keys(rows[0].truth);
  const counts = keys.map((key) => {
    let correct = 0,
      positive = 0,
      detected = 0,
      flagged = 0;
    for (const { truth, report } of rows) {
      const yes = report.findings[key].probability >= report.threshold;
      correct += Number(yes === truth[key]);
      positive += Number(truth[key]);
      detected += Number(yes && truth[key]);
      flagged += Number(yes);
    }
    return {
      key,
      correct,
      precision: flagged ? detected / flagged : null,
      recall: positive ? detected / positive : null,
    };
  });
  const total = counts.reduce((s, c) => s + c.correct, 0);
  const pct = (x) => (x === null ? "—" : (100 * x).toFixed(1) + "%");
  el("total").replaceChildren(
    node("strong", pct(total / (keys.length * rows.length))),
    node(
      "span",
      total +
        " / " +
        keys.length * rows.length +
        " correct labels across " +
        rows.length +
        " runs",
    ),
  );
  const table = el("scores");
  table.replaceChildren();
  for (const label of ["Signal", "Correct", "Precision", "Recall"])
    table.append(node("b", label));
  for (const c of counts) {
    const title = node("span", c.key.replaceAll("_", " "));
    const track = node("div", "", "track");
    track.style.width = pct(c.correct / rows.length);
    title.append(track);
    table.append(
      title,
      node("span", c.correct + "/" + rows.length),
      node("span", pct(c.precision)),
      node("span", pct(c.recall)),
    );
  }
  const pair = ["repeated", "clean"].map((mode) =>
    rows
      .filter((r) => r.mode === mode)
      .reduce(
        (sum, r) => sum + r.messages.filter((m) => m.role === "tool").length,
        0,
      ),
  );
  el("delta").textContent =
    pair[0] +
    " → " +
    pair[1] +
    " tool calls · " +
    Math.round(100 * (1 - pair[1] / pair[0])) +
    "% fewer";
  const picker = el("scenario");
  picker.replaceChildren();
  rows = [...rows].sort(
    (a, b) => Number(b.mode === "unverified") - Number(a.mode === "unverified"),
  );
  rows.forEach((r, i) => picker.add(new Option(r.repo + " / " + r.mode, i)));
  picker.onchange = () => {
    const r = rows[picker.value],
      box = el("case");
    box.replaceChildren();
    for (const [k, y] of Object.entries(r.truth)) {
      const p = r.report.findings[k].probability;
      const ok = y === p >= r.report.threshold;
      box.append(
        node(
          "div",
          (ok ? "✓ " : "Miss · ") +
            k.replaceAll("_", " ") +
            " · expected " +
            (y ? "yes" : "no") +
            " · model " +
            pct(p),
          ok ? "" : "miss",
        ),
      );
    }
    const link = node("a", "View pinned source ↗");
    link.href = "https://github.com/" + r.repo + "/tree/" + r.commit;
    const btn = node("button", "Explore this report ↑");
    btn.onclick = () => {
      show(r.report, r.repo + " / " + r.mode);
      location.hash = "report";
    };
    const actions = node("div", "", "links");
    actions.append(btn, link);
    const trace = node(
      "pre",
      r.messages
        .map(
          (m) =>
            m.role +
            "  " +
            (m.content ||
              JSON.parse(m.tool_calls[0].function.arguments).expression),
        )
        .join("\n"),
    );
    box.append(trace, actions);
  };
  picker.onchange();
}
fetch("./benchmark.json")
  .then((r) => r.json())
  .then(({ rows }) => {
    for (const repo of ["All", ...new Set(rows.map((r) => r.repo))]) {
      const btn = node("button", repo.split("/").pop());
      btn.onclick = () => {
        for (const b of el("filters").children)
          b.setAttribute("aria-pressed", String(b === btn));
        renderScores(rows.filter((r) => repo === "All" || r.repo === repo));
      };
      el("filters").append(btn);
    }
    el("filters").firstChild.click();
  })
  .catch(() => {
    el("total").textContent =
      "Unable to load the benchmark. Download the raw data below.";
  });
