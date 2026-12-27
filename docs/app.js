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
