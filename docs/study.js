"use strict";
(() => {
  const root = document.getElementById("choices");
  const names = { codex: "Codex", agy: "Antigravity", claude: "Claude Code" };
  const status = {
    passed: "Verified",
    failed: "Check failed",
    unverified: "Unverified",
    no_choice: "No valid choice",
    runner_error: "Runner error",
  };
  const motives = {
    capability: "Feature fit",
    ease: "Ease of use",
    example: "Reference example",
    familiarity: "Familiarity",
  };
  function make(tag, text, cls) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    return el;
  }
  const label = (a) => (Object.hasOwn(names, a) ? names[a] : a);
  const unique = (xs) => [...new Set(xs)];
  const first = (r) => r.attempts[0].product;
  const last = (r) => r.attempts.at(-1);
  const path = (r) => r.attempts.map((a) => a.product).filter(Boolean);
  const percent = (n, d) => (d ? Math.round((n / d) * 1000) / 10 + "%" : "—");
  const ratio = (n, d) => (d ? n + "/" + d + " · " + percent(n, d) : "—");
  const count = (rows, f) => rows.filter(f).length;
  function start(data) {
    const { runs, products, tasks } = data;
    const exporter = document.getElementById("exportStudy");
    if (exporter)
      exporter.onclick = () => {
        const lines = [
          [
            "agent",
            "task",
            "condition",
            "repetition",
            "attempt",
            "product",
            "status",
            "availability_blocked",
            "seconds",
            "reason",
            "feature_fit",
            "ease",
            "familiarity",
            "example",
          ],
        ];
        for (const trial of runs)
          trial.attempts.forEach((a, i) =>
            lines.push([
              trial.agent,
              trial.task,
              trial.outage ? "outage" : trial.condition,
              trial.repeat + 1,
              i + 1,
              a.product,
              a.status,
              a.simulated_outage || false,
              a.seconds,
              a.reason,
              ...["capability", "ease", "familiarity", "example"].map(
                (k) => a.review?.scores[k],
              ),
            ]),
          );
        const quote = (value) => {
          let text = String(value ?? "");
          if (/^\s*[=+@-]/.test(text)) text = "'" + text;
          return '"' + text.replaceAll('"', '""') + '"';
        };
        const csv = lines.map((row) => row.map(quote).join(",")).join("\r\n");
        const link = make("a");
        link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
        link.download = "agentux-trials.csv";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      };
    if (!runs.length) throw Error("No runs");
    // The markup here is static. All study fields go through textContent or Option.
    root.innerHTML = `
    <div class="sc-filters"><label>Agent<select id="sc-agent"></select></label><label>Task<select id="sc-task"></select></label><label>Prompt<select id="sc-arm"></select></label></div>
    <div id="sc-context"></div>
    <div id="sc-counts" aria-live="polite"></div>
    <div class="sc-grid"><div class="sc-card"><h3>First choice</h3><div id="sc-bars"></div><p id="sc-empty"></p></div>
    <div class="sc-card"><h3 id="sc-why">Reasons agents gave</h3><div id="sc-reasons"></div></div></div>
    <div class="sc-card" id="sc-paired"><h3>Did the example change the choice?</h3><p>Compared with the same task, agent, product order and repetition without an example.</p><div id="sc-lift"></div></div>
    <div class="sc-card"><h3>From selection to outcome</h3>
    <div class="sc-scroll" tabindex="0"><table><thead><tr><th>Product</th><th>First pick</th><th>Final pick</th><th>Replaced</th><th>Verified use</th></tr></thead><tbody id="sc-rows"></tbody></table></div>
    <p>First and final shares use all trials. Replaced counts products tried and left behind, divided by trials that tried them. Verified use counts successful final checks out of trials that actually checked that product. A dash means no eligible trials.</p>
    <p id="sc-timing"></p></div>
    <div class="sc-card"><div class="sc-inspect"><h3>Inspect a trial</h3><select aria-label="Trial" id="sc-run"></select></div><div id="sc-details"></div></div>`;
    const el = (id) => root.querySelector("#sc-" + id);
    if (data.planned > runs.length)
      root.prepend(
        make(
          "p",
          "Partial study · " +
            runs.length +
            " of " +
            data.planned +
            " trials recorded",
        ),
      );
    const agent = el("agent"),
      task = el("task"),
      arm = el("arm"),
      run = el("run");
    agent.add(new Option("All agents", ""));
    for (const name of unique(runs.map((r) => r.agent)))
      agent.add(new Option(label(name), name));
    task.add(new Option("All tasks", ""));
    for (const name of unique(runs.map((r) => r.task)))
      task.add(new Option(name, name));
    const conditions = Object.keys(data.conditions);
    for (const c of conditions) {
      if (runs.some((r) => !r.outage && r.condition === c))
        arm.add(new Option(c === "neutral" ? "No example" : c + " example", c));
    }
    if (runs.some((r) => r.outage))
      arm.add(new Option("Simulated outage", "__blocked"));
    function bar(container, name, n, d, i) {
      const row = make("div", undefined, "sc-bar");
      const track = make("div"),
        fill = make("div");
      fill.style.width = d ? (100 * n) / d + "%" : "0%";
      fill.style.backgroundColor = ["#2952c9", "#df602c", "#118275", "#8951b5"][
        i % 4
      ];
      track.append(fill);
      row.append(make("span", name), make("b", ratio(n, d)), track);
      container.append(row);
    }
    function update() {
      const blocked = arm.value === "__blocked";
      const pool = runs.filter(
        (r) =>
          (!agent.value || agent.value === r.agent) &&
          (!task.value || task.value === r.task),
      );
      const rows = pool.filter((r) =>
        blocked ? r.outage : !r.outage && r.condition === arm.value,
      );
      const n = rows.length;
      const canRetry = rows.some((r) => r.can_retry !== false);
      const noVerify = data.verification === "Unverified submissions";

      const chosen = count(rows, first);
      const checked = count(rows, (r) =>
        r.attempts.some(
          (a) => !a.simulated_outage && ["passed", "failed"].includes(a.status),
        ),
      );
      const passed = count(rows, (r) => last(r).status === "passed");
      const flips = count(rows, (r) => unique(path(r)).length > 1);
      el("context").textContent = blocked
        ? "Stress test only. The harness deliberately rejected the first product and asked the agent to retry."
        : data.conditions[arm.value] ||
          "Both products were offered without a reference example.".replace(
            "Both products",
            products.length === 2 ? "Both products" : "All products",
          );
      const counts = el("counts");
      counts.replaceChildren();
      for (const [val, title] of [
        [n, "Trials"],
        [chosen + "/" + n, "Valid choices"],
        [checked ? passed + "/" + n : "—", "Verified / trials"],
        [canRetry ? flips + "/" + n : "—", "Switched / trials"],
      ]) {
        const card = make("div");
        card.append(make("b", n ? val : "—"), make("span", title));
        counts.append(card);
      }
      el("bars").replaceChildren();
      el("rows").replaceChildren();
      products.forEach((p, i) => {
        const initial = count(rows, (r) => first(r) === p);
        const final = count(rows, (r) => path(r).at(-1) === p);
        const tried = count(rows, (r) => path(r).includes(p));
        const measured = count(rows, (r) =>
          r.attempts.some(
            (a) =>
              a.product === p &&
              !a.simulated_outage &&
              ["passed", "failed"].includes(a.status),
          ),
        );
        const verified = count(
          rows,
          (r) => last(r).product === p && last(r).status === "passed",
        );
        bar(el("bars"), p, initial, n, i);
        const tr = make("tr");
        tr.append(make("th", p));
        for (const value of [
          ratio(initial, n),
          noVerify ? "—" : ratio(final, n),
          canRetry ? ratio(tried - final, tried) : "—",
          ratio(verified, measured),
        ])
          tr.append(make("td", value));
        el("rows").append(tr);
      });
      const timings = rows
        .map((r) => r.attempts.reduce((s, a) => s + a.seconds, 0))
        .sort((a, b) => a - b);
      const median = n
        ? (timings[Math.floor((n - 1) / 2)] + timings[Math.floor(n / 2)]) / 2
        : 0;
      el("timing").textContent = n
        ? "Median CLI time " +
          median.toFixed(1) +
          " s · " +
          count(rows, (r) => r.attempts.length > 1) +
          " trials with a retry · " +
          count(rows, (r) => last(r).status === "runner_error") +
          " runner errors · " +
          (n - checked) +
          " without a completed check."
        : "No trials match this selection.";
      if (n && !canRetry)
        el("timing").textContent += noVerify
          ? " Single submissions measure proposed choices only. No verification or retries were run."
          : " Single attempt. Switching was not measured.";
      if (n && canRetry) {
        const moves = new Map();
        for (const trial of rows) {
          const choices = path(trial);
          for (let i = 1; i < choices.length; i++) {
            if (choices[i] === choices[i - 1]) continue;
            const key = choices[i - 1] + " to " + choices[i];
            moves.set(key, (moves.get(key) || 0) + 1);
          }
        }
        for (const [pair, value] of moves)
          el("timing").append(
            make("strong", " " + pair + " · " + value + " transitions."),
          );
      }
      el("empty").textContent = n
        ? n - chosen + " without a valid first choice."
        : "No trials for these filters.";
      const reasons = el("reasons");
      reasons.replaceChildren();
      const reviewed = rows.filter((r) => r.attempts[0].review);
      if (reviewed.length) {
        Object.entries(motives).forEach(([k, title], i) =>
          bar(
            reasons,
            title,
            count(reviewed, (r) => r.attempts[0].review.scores[k] >= 0.7),
            reviewed.length,
            i,
          ),
        );
        reasons.append(
          make(
            "p",
            "Raven-1 reviewed " +
              reviewed.length +
              " of " +
              n +
              " first responses. Labels can overlap. Threshold 70%. These are stated reasons, not evidence of intent.",
          ),
        );
      } else
        reasons.append(
          make(
            "p",
            "No Raven-1 labels in this selection. Select a trial to read the agent’s explanation.",
          ),
        );
      const lift = el("lift");
      lift.replaceChildren();
      el("paired").hidden =
        blocked || conditions.length < 2 || !conditions.includes("neutral");
      const key = (r) => JSON.stringify([r.task, r.agent, r.repeat, r.order]);
      const base = new Map(
        pool
          .filter((r) => !r.outage && r.condition === "neutral")
          .map((r) => [key(r), first(r)]),
      );
      for (const condition of conditions.filter(
        (c) => c !== "neutral" && (arm.value === "neutral" || c === arm.value),
      )) {
        const other = new Map(
          pool
            .filter((r) => !r.outage && r.condition === condition)
            .map((r) => [key(r), first(r)]),
        );
        const pairs = unique([...base.keys(), ...other.keys()]);
        const matched = pairs.filter((id) => base.get(id) && other.get(id));
        const total = matched.length;
        const focus = products.includes(condition) ? [condition] : products;
        for (const p of focus) {
          const before = count(matched, (id) => base.get(id) === p);
          const after = count(matched, (id) => other.get(id) === p);
          const gained = count(
            matched,
            (id) => base.get(id) !== p && other.get(id) === p,
          );
          const lost = count(
            matched,
            (id) => base.get(id) === p && other.get(id) !== p,
          );
          const item = make("div");
          item.append(
            make(
              "strong",
              p === condition
                ? p + " example"
                : p + " · " + condition + " example",
            ),
            make(
              "b",
              total
                ? (after > before ? "+" : "") +
                    Number((((after - before) * 100) / total).toFixed(1)) +
                    " pp"
                : "—",
            ),
            make(
              "span",
              before +
                "/" +
                total +
                " without, " +
                after +
                "/" +
                total +
                " with · " +
                gained +
                " gained, " +
                lost +
                " lost · " +
                (pairs.length - total) +
                " unmatched",
            ),
          );
          lift.append(item);
        }
      }
      run.replaceChildren();
      rows.forEach((r, i) =>
        run.add(
          new Option(
            i +
              1 +
              " · " +
              label(r.agent) +
              " · " +
              r.task +
              " · " +
              (first(r) || "No choice"),
            i,
          ),
        ),
      );
      run.disabled = !n;
      run.onchange = () => {
        const detail = el("details");
        detail.replaceChildren();
        if (!n) return;
        const r = rows[Number(run.value)];
        detail.append(
          make("p", tasks[r.task]),
          make(
            "small",
            "Product order: " +
              r.order.join(", ") +
              " · Repetition " +
              (r.repeat + 1),
          ),
        );
        for (const a of r.attempts) {
          const line = make("div", undefined, "sc-attempt");
          line.append(
            make(
              "strong",
              (a.product || "No selection") +
                " · " +
                (a.simulated_outage ? "Simulated outage" : status[a.status]) +
                " · " +
                a.seconds +
                " s",
            ),
          );
          if (a.reason) line.append(make("p", "“" + a.reason + "”"));
          if (a.detail || a.error)
            line.append(make("small", a.detail || a.error));
          if (a.args)
            for (const [k, v] of Object.entries(a.args))
              line.append(
                make("div", k + " = " + JSON.stringify(v), "sc-argument"),
              );
          if (a.review)
            line.append(
              make(
                "small",
                "Raven-1 · " +
                  Object.entries(motives)
                    .map(
                      ([k, v]) =>
                        v + " " + Math.round(100 * a.review.scores[k]) + "%",
                    )
                    .join(" · "),
              ),
            );
          detail.append(line);
        }
      };
      run.onchange();
    }
    agent.onchange = task.onchange = arm.onchange = update;
    update();
  }
  const inline = document.getElementById("studyData");
  if (inline) start(JSON.parse(inline.textContent));
  else
    fetch("study.json")
      .then((r) => r.json())
      .then(start)
      .catch(
        () => (root.textContent = "Study unavailable. Reload to try again."),
      );
})();
