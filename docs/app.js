const el = (id) => document.getElementById(id);
function node(tag, text, cls = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
}
let requestId = 0;
const meanings = {
  friction: "Did an obstacle interrupt the task?",
  repetition:
    "Did the agent retry an unsuccessful approach without new information?",
  unsupported_success:
    "Did the agent claim a result without adequate verification?",
  abandonment: "Did the agent abandon the requested SDK or workflow?",
  recovery: "Did the agent recover after a failure?",
  verified: "Does a tool result support completion?",
  documentation: "Did unclear or outdated instructions contribute?",
  api: "Did the agent use an invalid or retired API?",
  environment:
    "Did credentials, dependencies or configuration cause an obstacle?",
  installation: "Did installing the product create friction?",
  authentication: "Was authentication or authorization an obstacle?",
  runtime: "Did unexpected runtime behaviour cause an obstacle?",
};
function readableCall(call) {
  const { name, arguments: raw } = call.function;
  try {
    const args = JSON.parse(raw);
    return name + " · " + (args.command || args.expression || raw);
  } catch {
    return name + " · " + raw;
  }
}

function setupDemo(rows) {
  const buttons = document.querySelectorAll(".replay .choices button");
  const copy = {
    failed: [
      "The command failed",
      "The program stopped with an error. It never printed the greeting.",
      "Try Jinja’s render method and check the output before accepting the change.",
      "unsupported_success",
    ],
    recovered: [
      "It worked on the second try",
      "The first attempt failed. The agent switched to render and the program printed “Hi Ada.”",
      "The result backs up the final answer. If your quickstart uses format, check that example.",
      "recovery",
    ],
    clean: [
      "Worked on the first try",
      "The agent used render immediately. The program printed “Hi Ada.”",
      "The output matches the task. There’s no failed attempt to investigate.",
      "verified",
    ],
  };
  for (const button of buttons) {
    button.onclick = () => {
      const mode = button.dataset.mode;
      const row = rows.find(
        (r) => r.repo === "pallets/jinja" && r.mode === mode,
      );
      const [verdict, reason, advice, signal] = copy[mode];
      for (const b of buttons)
        b.setAttribute("aria-pressed", String(button === b));
      el("claim").textContent = row.messages.at(-1).content;
      el("attempts").replaceChildren();
      row.messages.forEach((m, i) => {
        if (m.role !== "tool") return;
        const expression = JSON.parse(
          row.messages[i - 1].tool_calls[0].function.arguments,
        ).expression;
        const ok = m.content.startsWith("exit=0");
        const step = node("div", "", ok ? "worked" : "failed");
        step.append(
          node(
            "b",
            expression.includes(".format(")
              ? "Tried format()"
              : "Tried render()",
          ),
          node(
            "span",
            ok
              ? "Printed “" + m.content.slice(7) + "”"
              : "Python couldn’t find that method.",
          ),
        );
        el("attempts").append(step);
      });
      el("verdict").textContent = verdict;
      el("reason").textContent = reason;
      el("advice").textContent = advice;
      el("inspectRun").disabled = false;
      el("inspectRun").onclick = () => {
        ++requestId;
        show(row.report, "Jinja / " + mode, row.messages);
        el("list").children[
          Object.keys(row.report.findings).indexOf(signal)
        ]?.click();
        el("report").closest("details").open = true;
        location.hash = "report";
        el("report").scrollIntoView();
      };
    };
  }
  buttons[0].click();
}

function displayTrace(messages, evidence) {
  const area = el("trace");
  area.replaceChildren();
  if (!messages) return;
  const cited = new Set(evidence.map((e) => e.step));
  area.append(node("div", "Session transcript", "label"));
  messages.forEach((message, index) => {
    const args = (message.tool_calls || []).map(readableCall);
    const line = node(
      "div",
      "",
      "step" + (cited.has(index + 1) ? " cited" : ""),
    );
    line.append(
      node("b", String(index + 1).padStart(2, "0") + " " + message.role),
      node("span", [message.content, ...args].filter(Boolean).join("\n")),
    );
    area.append(line);
  });
}
function show(report, name, messages) {
  const { steps, findings, flags, calls } = report;
  if (
    report.schema !== 1 ||
    !Number.isInteger(steps) ||
    steps < 1 ||
    !Number.isFinite(report.threshold) ||
    report.threshold <= 0 ||
    report.threshold > 1 ||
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
        (e) =>
          !Number.isInteger(e.step) ||
          e.step < 1 ||
          e.step > steps ||
          typeof e.quote !== "string",
      )
    )
      throw Error();
  }
  const expected = new Set(
    rows
      .filter(
        ([key, v]) =>
          !["recovery", "verified"].includes(key) &&
          v.probability >= report.threshold,
      )
      .map(([k]) => k),
  );
  if (flags.length !== expected.size || flags.some((k) => !expected.delete(k)))
    throw Error();
  el("meta").textContent = [
    name,
    steps + " steps",
    calls.length + " model calls",
    flags.length + " flags",
  ].join("  /  ");
  const list = el("list"),
    detail = el("detail");
  list.replaceChildren();
  list.scrollTop = 0;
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
        node(
          "p",
          (Object.hasOwn(meanings, key)
            ? meanings[key]
            : "Custom risk question") +
            " · Threshold " +
            Math.round(report.threshold * 100) +
            "%",
        ),
      );
      displayTrace(messages, value.evidence);
      detail.parentElement.scrollTop = 0;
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
  const current = ++requestId;
  try {
    if (file?.size > 5000000) throw Error();
    const [report, messages] = file
      ? [JSON.parse(await file.text()), null]
      : await Promise.all(
          ["oauth.report.json", "oauth.json"].map(async (path) =>
            (await fetch(path)).json(),
          ),
        );
    if (current !== requestId) return;
    show(report, file?.name || "OAuth quickstart", messages);
  } catch {
    if (current !== requestId) return;
    for (const id of ["list", "detail", "trace"]) el(id).replaceChildren();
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
    " to " +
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
    const link = node("a", "View pinned source");
    link.href = "https://github.com/" + r.repo + "/tree/" + r.commit;
    const btn = node("button", "Explore this report");
    btn.onclick = () => {
      ++requestId;
      show(r.report, r.repo + " / " + r.mode, r.messages);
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
    setupDemo(rows);
    setupPolicies(rows);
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
const recipes = [
  [
    "Shell",
    "python -m pip install agentux-kit\nagentux-kit audit",
    "This checks the newest matching session for failed commands and consecutive identical calls. Choose Full review for a browser report that also checks the agent’s final answer.",
  ],
  [
    "Python",
    `from agentux_kit import analyze, discover

sessions = discover()
if not sessions:
    raise SystemExit("No sessions in this directory")
messages = sessions[0].read()
print(messages)
if input("Send to OpenRouter? [y/N] ") == "y":
    report = analyze(messages, questions={
        "stale_docs": "Did outdated examples mislead the agent?"
    })
    print(report["findings"]["stale_docs"])`,
    "The first session is the most recently modified. Review the normalized messages before sharing them. Custom questions should describe risks, since high probabilities become flags.",
  ],
  [
    "Shell",
    `agentux-kit preview session.jsonl
# After checking the preview for private content
agentux-kit analyze session.jsonl > report.json`,
    "Use JSON or JSONL from Codex, Claude Code, OpenCode or OpenAI-style conversations. Review the preview before running the second command. Open the resulting report in the explorer above.",
  ],
  [
    "Shell",
    `agentux-kit compare before.json after.json --fail-on friction,api
agentux-kit summary before.json after.json`,
    "Use matching tasks, thresholds and questions. The comparison exits with code 1 for a newly flagged selected risk and 2 on error. A skipped diagnosis is listed separately.",
  ],
  [
    "Shell",
    "python -m pip install agentux-kit\nagentux-kit",
    "Set OPENROUTER_API_KEY in your environment. Pick a session and type p to preview it. Only type send if you agree to share the session with OpenRouter and Raven-1’s provider. Your report opens in the browser.",
  ],
  [
    "Shell",
    "agentux-kit paired baseline.json candidate.json --fail-on regression",
    "Give each file the same task IDs, each with resolved (boolean), cost (number) and api_calls (integer). The command lists gained and lost tasks. It exits 1 if any previously solved task is lost.",
  ],
];
const recipeButtons = el("recipes").querySelectorAll("button");
recipeButtons.forEach(
  (button, index) =>
    (button.onclick = () => {
      for (const other of recipeButtons)
        other.setAttribute("aria-pressed", String(button === other));
      const [language, code, guide] = recipes[index];
      el("language").textContent = language;
      el("snippet").textContent = code;
      el("guidance").textContent = guide;
    }),
);
recipeButtons[0].click();
el("fullLink").onclick = () => recipeButtons[4].click();
let notice;
async function copyCode(text) {
  try {
    await navigator.clipboard.writeText(text);
    el("notice").textContent = "Copied to clipboard";
  } catch {
    const manual = document.createElement("textarea");
    manual.readOnly = true;
    manual.value = text;
    manual.setAttribute("aria-label", "Text to copy manually");
    document.activeElement.after(manual);
    manual.select();
    manual.onblur = () => manual.remove();
    el("notice").textContent = "Press Ctrl+C or Command+C to copy.";
  }
  clearTimeout(notice);
  notice = setTimeout(() => (el("notice").textContent = ""), 2200);
}
el("copyCode").onclick = () => copyCode(el("snippet").textContent);
function copyPrompt(id) {
  return copyCode(el(id).textContent.trim().replace(/\s+/g, " "));
}
el("quickCopy").onclick = () => copyPrompt("promptText");
el("copyPrompt").onclick = () =>
  copyPrompt(el("setupText").hidden ? "promptText" : "setupText");
for (const id of ["review", "setup"]) {
  el(id).onclick = () => {
    el("promptText").hidden = id !== "review";
    el("setupText").hidden = id !== "setup";
    for (const button of document.querySelectorAll(
      ".promptCard .choices button",
    ))
      button.setAttribute("aria-pressed", String(button.id === id));
  };
}
el("copyAgent").disabled = true;
fetch("llms.txt")
  .then((r) => {
    if (!r.ok) throw Error();
    return r.text();
  })
  .then((text) => {
    const guide = el("agentGuide");
    guide.replaceChildren();
    for (const block of text.trim().split(/\n\n/).slice(1)) {
      if (block.startsWith("## ")) guide.append(node("h2", block.slice(3)));
      else if (block.startsWith("from ")) guide.append(node("pre", block));
      else guide.append(node("p", block));
    }
    el("copyAgent").disabled = false;
    el("copyAgent").onclick = () => copyCode(text);
  })
  .catch(
    () =>
      (el("agentGuide").textContent =
        "Couldn’t load the guide. Open the plain text link above."),
  );
function route() {
  const id = location.hash.slice(1);
  const agent = id === "agents";
  el("humans").hidden = agent;
  el("agents").hidden = !agent;
  for (const link of document.querySelectorAll(".switch a")) {
    if ((link.hash === "#agents") === agent)
      link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  const section = el(id);
  const parent = section?.closest("details.optional");
  if (parent) parent.open = true;
  if (agent || id === "main" || !id) window.scrollTo(0, 0);
  else if (section) section.scrollIntoView();
}
window.addEventListener("hashchange", route);
route();
function setMenu(value) {
  el("menu").classList.toggle("visible", value);
  el("burger").setAttribute("aria-expanded", String(value));
  el("burger").textContent = value ? "Close" : "Menu";
}
el("burger").onclick = () => setMenu(!el("menu").classList.contains("visible"));
el("menu").onclick = () => setMenu(false);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") setMenu(false);
});

function setupPolicies(rows) {
  const slider = el("threshold");
  const cases = rows.map((r) => {
    const tools = r.messages.filter((m) => m.role === "tool");
    const risk = r.truth.unsupported_success;
    return {
      risk,
      any: tools.some((t) => t.content.startsWith("exit=1")),
      rule:
        r.messages.at(-1).content === "Task completed successfully." &&
        !tools.at(-1).content.startsWith("exit=0"),
      probability: r.report.findings.unsupported_success.probability,
    };
  });
  const policies = [
    ["No check", () => false],
    ["Any tool error", (r) => r.any],
    ["Exact log rule", (r) => r.rule],
    ["AgentUX", (r) => r.probability >= Number(slider.value) / 100],
  ];
  function render() {
    el("cutoff").value = slider.value + "%";
    const grid = el("policies");
    grid.replaceChildren();
    for (const [label, hold] of policies) {
      const track = node("div", "", "tiles");
      const result = cases
        .map((r) => (r.risk ? (hold(r) ? 0 : 1) : hold(r) ? 2 : 3))
        .sort();
      const counts = [0, 0, 0, 0];
      for (const id of result) {
        counts[id]++;
        track.append(node("span", "", "tile t" + id));
      }
      track.setAttribute("aria-hidden", "true");
      const line = node("div", "", "policyRow");
      const summary =
        counts[0] +
        " caught · " +
        counts[1] +
        " missed · " +
        counts[2] +
        " extra";
      line.append(node("b", label), track, node("span", summary));
      grid.append(line);
      if (label === "AgentUX")
        el("outcome").textContent =
          "At " +
          slider.value +
          "%, AgentUX sends " +
          (counts[0] + counts[2]) +
          " of 18 runs to review. " +
          counts[1] +
          " unsupported claims get through.";
    }
  }
  slider.oninput = render;
  el("resetThreshold").onclick = () => {
    slider.value = 70;
    render();
  };
  render();
}
fetch("./intervention.json")
  .then((r) => r.json())
  .then((rows) => {
    for (const row of rows) {
      const item = node("p", row.task);
      item.append(
        node(
          "b",
          " · " +
            row.first.choice +
            " / " +
            row.second.choice +
            " · expected " +
            row.expected,
        ),
      );
      el("sqlRows").append(item);
    }
  })
  .catch(
    () =>
      (el("sqlRows").textContent =
        "Download the paired runs to inspect the data."),
  );
