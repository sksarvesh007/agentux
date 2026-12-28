"use strict";
{
  const project = document.getElementById("change");
  const test = document.getElementById("checkName");
  const controls = document.querySelectorAll("#experiments button");
  const messages = {
    lost_check:
      "The original test caught a change. The updated suite no longer checks this test in the same way. Confirm whether the behavior should have changed.",
    changed_contract:
      "Each test passes on its own version and rejects the other. Check which behavior the specification calls for.",
    removed:
      "This test disappeared or was skipped. It still passed on the new code, so its removal alone doesn't demonstrate a regression.",
    new_check:
      "This test catches the previous behavior and passes after the fix.",
    already_passed:
      "The new test already passed on the original code. It doesn't demonstrate the fix by itself.",
    uncertain:
      "An error or an ambiguous result prevented a stable assertion comparison. Inspect the test manually.",
    failing: "The updated test rejects the changed code.",
    unchanged: "The test outcome stayed the same.",
  };
  const names = {
    pass: "Passed",
    fail: "Assertion failed",
    missing: "Absent",
    skip: "Skipped",
    unstable: "Inconsistent",
    error: "Error",
  };
  let trial = "rollback";
  function start(cases) {
    cases.forEach((item, i) =>
      project.add(
        new Option(
          item.repo +
            " · " +
            item.commit.slice(0, 7) +
            " · " +
            item.target.split("/").pop(),
          i,
        ),
      ),
    );
    function render() {
      const item = cases[project.value];
      const report = item.reports[trial];
      const order = Object.keys(messages);
      const rows = [...report.rows].sort(
        (a, b) => order.indexOf(a.finding) - order.indexOf(b.finding),
      );
      document.getElementById("changeSource").href =
        "https://github.com/pallets/" + item.repo + "/commit/" + item.commit;
      const broken = rows.filter(
        (r) => r.states[0] === "pass" && r.states[1] === "fail",
      ).length;
      document.getElementById("crossSummary").textContent =
        (report.candidate_green
          ? "Updated suite passed"
          : "Updated suite failed") +
        " · " +
        broken +
        " original assertion " +
        (broken === 1 ? "failure" : "failures");
      test.replaceChildren();
      rows.forEach((row, i) =>
        test.add(
          new Option(
            row.test.split("::").slice(1).join(" · ") +
              " · " +
              row.finding.replaceAll("_", " "),
            i,
          ),
        ),
      );
      test.onchange = () => {
        const row = rows[test.value];
        document.querySelectorAll("#crossTable td").forEach((cell, i) => {
          cell.textContent = names[row.states[i]];
          cell.dataset.state = row.states[i];
        });
        document.getElementById("crossStory").textContent =
          messages[row.finding];
      };
      test.onchange();
    }
    project.onchange = render;
    controls.forEach(
      (button) =>
        (button.onclick = () => {
          trial = button.dataset.trial;
          controls.forEach((b) =>
            b.setAttribute("aria-pressed", String(b === button)),
          );
          render();
        }),
    );
    render();
  }
  document.getElementById("copyCheck").onclick = () =>
    copyCode(document.querySelector(".crossTry code").textContent);
  fetch("crosscheck.json")
    .then((r) => r.json())
    .then(start)
    .catch(() => {
      document.getElementById("crossSummary").textContent =
        "Unable to load the recorded test results. Please reload.";
    });
}

{
  const pick = document.getElementById("bug");
  const variants = document.querySelectorAll("#variants button");
  const replay = document.getElementById("replayBug");
  const note = document.getElementById("bugResult");
  const titles = [
    "Click · Missing error message",
    "Click · Wrong flag value",
    "Jinja · Incorrect email links",
    "Jinja · Copying a missing value",
    "Jinja · Variable order",
  ];
  let edit = "weaker";
  let historical = false;
  function start(items) {
    items.forEach((item, i) => pick.add(new Option(titles[i], i)));
    function render() {
      const item = items[pick.value];
      const variant = item.reports[edit];
      document.getElementById("original").textContent =
        "assert " + item.original;
      document.getElementById("edited").textContent =
        "assert " + variant.assertion;
      document.getElementById("bugSource").href =
        "https://github.com/pallets/" + item.repo + "/commit/" + item.commit;
      if (
        !variant.candidate_green ||
        !variant.rows.length ||
        variant.rows.some(
          (row) =>
            row.states.length !== 6 ||
            row.states.slice(0, 4).some((s) => s !== "pass") ||
            row.states.slice(4).some((s) => !["pass", "fail"].includes(s)),
        )
      ) {
        note.textContent = "Inconclusive replay. Inspect the original patch.";
        for (const id of ["originalResult", "editedResult"])
          document.getElementById(id).textContent = "Unknown";
        return;
      }
      const counts = [0, 1].map(
        (n) => variant.rows.filter((r) => r.states[4 + n] === "fail").length,
      );
      for (const [i, id] of ["originalResult", "editedResult"].entries()) {
        const cell = document.getElementById(id);
        cell.textContent = historical
          ? counts[i]
            ? "Caught the bug"
            : "Missed the bug"
          : "Passed on fixed code";
        cell.classList.toggle("lost", historical && !counts[i]);
      }
      replay.textContent = historical ? "Show fixed code" : "Replay the bug";
      const lost = variant.rows.filter(
        (row) => row.finding === "lost_detection",
      ).length;
      note.textContent = !historical
        ? "Both versions pass on the fixed code. Replay the historical bug to compare them."
        : lost
          ? "The edited test passed on buggy code. " +
            lost +
            " of " +
            variant.rows.length +
            " test cases lost the ability to catch this bug."
          : "Both versions caught the historical bug. That only tells us about this particular bug.";
    }
    replay.disabled = false;
    replay.onclick = () => {
      historical = !historical;
      render();
    };
    pick.onchange = render;
    variants.forEach(
      (button) =>
        (button.onclick = () => {
          edit = button.dataset.edit;
          variants.forEach((b) =>
            b.setAttribute("aria-pressed", String(button === b)),
          );
          render();
        }),
    );
    render();
  }
  fetch("challenge.json")
    .then((r) => r.json())
    .then(start)
    .catch(
      () => (note.textContent = "Unable to load the replay. Please reload."),
    );
}
