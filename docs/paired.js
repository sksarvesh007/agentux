"use strict";
async function startPairs() {
  const response = await fetch("./paired.json");
  if (!response.ok) throw Error();
  const { rows, sources } = await response.json();
  el("claudeSource").href = sources[0];
  el("geminiSource").href = sources[1];
  const repo = (row) =>
    row[0].split("__")[0] + "/" + row[0].split("__")[1].replace(/-\d+$/, "");
  const status = (row) => Number(row[1]) + 2 * Number(row[4]);
  const labels = ["Neither", "Claude only", "Gemini only", "Both"];
  const dollars = (n) => "$" + n.toFixed(2);
  const sum = (rows, i) => rows.reduce((n, row) => n + Number(row[i]), 0);
  for (const name of new Set(rows.map(repo)))
    el("project").add(new Option(name, name));
  let selected = [],
    page = 0;
  function renderRows() {
    const list = el("selection");
    list.replaceChildren();
    for (const row of selected.slice(page * 5, page * 5 + 5)) {
      const item = node("div", "", "issue");
      const link = node("a", row[0]);
      link.href =
        "https://github.com/" +
        repo(row) +
        "/issues/" +
        row[0].split("-").at(-1);
      item.append(
        link,
        node("b", labels[status(row)]),
        node("span", dollars(row[3]) + " / " + dollars(row[6])),
        node("span", row[2] + " / " + row[5] + " calls"),
      );
      list.append(item);
    }
    if (!selected.length)
      list.append(node("p", "No matching outcomes in this repository."));
    el("prev").disabled = page === 0;
    el("next").disabled = (page + 1) * 5 >= selected.length;
    el("pageNumber").textContent = selected.length
      ? "Page " + (page + 1) + " of " + Math.ceil(selected.length / 5)
      : "No results";
  }
  function update() {
    const category = el("category").value;
    selected = rows.filter(
      (row) =>
        (!el("project").value || repo(row) === el("project").value) &&
        (category === "all" ||
          String(status(row)) === category ||
          (category === "different" && row[1] !== row[4])),
    );
    const summary = el("pairSummary");
    summary.replaceChildren(node("h3", selected.length + " matching issues"));
    for (const [label, i] of [
      ["Claude", 1],
      ["Gemini", 4],
    ]) {
      summary.append(
        node(
          "div",
          label +
            " · " +
            sum(selected, i) +
            " solved · " +
            sum(selected, i + 1).toLocaleString("en-US") +
            " calls · " +
            dollars(sum(selected, i + 2)),
        ),
      );
    }
    const legend = node("div", "", "key");
    labels.forEach((label, i) =>
      legend.append(
        node(
          "span",
          label + " " + selected.filter((r) => status(r) === i).length,
          "color" + i,
        ),
      ),
    );
    summary.append(legend);
    el("issueMap").replaceChildren(
      ...selected.map((row) => node("i", "", "color" + status(row))),
    );
    el("downloadPairs").disabled = !selected.length;
    page = 0;
    renderRows();
  }
  el("prev").onclick = () => {
    page--;
    renderRows();
  };
  el("next").onclick = () => {
    page++;
    renderRows();
  };
  el("project").onchange = el("category").onchange = update;
  el("downloadPairs").onclick = () => {
    const csv = [
      "task,claude_solved,claude_calls,claude_cost,gemini_solved,gemini_calls,gemini_cost",
      ...selected.map((row) => row.join(",")),
    ].join("\n");
    const a = node("a", "");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = "agentux-pairs.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  update();
}
startPairs().catch(
  () =>
    (el("selection").textContent =
      "Unable to load paired data. Open the paired dataset below."),
);
