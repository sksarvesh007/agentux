# Design decisions

| Choice | Other options considered | Reason |
|---|---|---|
| agentux-raven distribution and agentux_raven import | agentux, raven-agentux | Existing PyPI project owns agentux. A distinct command avoids overwriting it. |
| Python 3.10+, synchronous HTTPX | asyncio first, requests, raw urllib | Familiar API, mock transport, bounded timeouts. |
| JSON reports with one-based steps | HTML-only, hosted database | Portable in CI and easy to inspect. |
| Six screen questions, conditional six-question investigation | Always call twice, one generic score | Keep the clean path cheap. Reserve four custom questions. |
| 0.70 adjustable threshold with raw evidence | Fixed letter grade, opaque composite | Confidence can be misleading. Readers can challenge findings. |
| Automatic project discovery, explicit send | Manual exports, silent background uploads | Users choose what leaves their machine. |
| Static Pages and local report viewer | Hosted dashboard, browser API key entry | No account or server-side transcript storage. |
| Original raven and stairway print with dark type on white | Contour lines, terminal screenshot | The thread connects the product name to tracing a failed step. |
| Interactive recorded run | Fabricated charts, live paid demo | Make real output inspectable without credentials. |
| Typed results and explicit skipped signals | Generic dicts, treat skipped as resolved | A skipped diagnosis does not demonstrate recovery. |
| Pinned public sources with scripted histories | Uncontrolled live workers, synthetic output only | Reproduce outcomes cheaply and inspect mistakes. |
| Accuracy, precision, recall and raw observations | Single leaderboard score | Show rare positives and both false negatives. |
| Independent portfolio with ink landscapes and warm type | Terminal, animated bento grid | A personal, repeatable print with the projects readable without interaction. |
| GitHub Trusted Publishing | Permanent upload token, manual uploads | Restrict publishing to the release workflow without storing a PyPI token. |
| Standalone HTML after analysis | Hosted reports, mandatory JSON import | Avoid a second manual step and keep evidence local. |
| Named product links and verbs | Arrow glyphs on every link | Describe the action in text and leave space for the artwork. |
| Local DM Sans and Space Grotesk | Remote web fonts, Arial | Consistent typography without third-party font requests. |
| Portfolio print switcher | Automatic carousel, separate gallery | Let visitors choose a tribute, enlarge it or create their own landscape. |
| Highlighted transcript steps in examples | Quote-only cards | Show what immediately preceded or followed an error. |
| Review policy replay with adjustable cutoff | Marketing percentage alone | Inspect misses and extra reviews against the same traces, including a deterministic tie. |
| Partial SQL pilot reported separately | Pool scripted and worker data | Six completed pairs cannot prove that the workflow raises task success. |
| Real raven photograph by Juan Lacruz | Generated hero illustration | Use an attributable photo in keeping with the requested visual direction. |
| Matched outcome analysis with explicit regressions | Aggregate leaderboard | Task-level flips can be obscured by a one-task net difference. |
| Offline tool audit alongside Raven | Requiring remote inference for every check | Expose directly measurable errors locally, reserve model inference for interpretation. |
| Racing helmet and mechanical raven with orbital lines | Wildlife photograph, ink illustration | The later Voyc brief calls for opposing subjects, restrained motion and a high-energy AgentUX identity. |
| Single annotation per benchmark group | Pool all runs into a global accuracy | Public outcomes, live classifier responses and a partial retry pilot measure different quantities. |
| AgentUX Kit, agentux-kit and agentux_kit | Model-specific name or an unrelated new product name | The short PyPI name belongs to someone else. A model-independent package keeps the existing brand and repository address. |
| Restore split hero with a credited real raven | Opposing generated racing figures | Keep the install command beside the photograph and retain the interactive research tools below. |
| Historical challenge with a supplied Git revision | Infer a test weakened from text or silently run arbitrary history | The user chooses a trusted bug. The edited test has to miss a failure the original assertion caught. |
| Four pairings plus two optional historical pairings | Check only the final suite or rerun the original suite | Original tests alone matched the nine assertion changes. Crossing both versions reveals changed expectations and lets us check which failures disappeared. |
| Explicit uncertainty and two repetitions | Treat collection errors or unstable failures as proof | A changed import can fail before an assertion runs. Keep successful pairings visible. |
| Local replay alongside Raven-1 | Ask the model to infer unobserved outcomes | Replay establishes behavior. Session review can suggest reasons for the edit. |
| Interactive recorded comparisons | Another raw file import or live execution of visitor code | Readers can switch between controls and altered tests without credentials or uploads. |
| A named shortlist with a neutral prompt | Infer adoption from library mentions or let the agent pick anything | A fixed menu lets us compare the same options across examples. It limits what we can claim about discovery. |
| Lead with counts, matched changes and a working request | Rank SDKs by a single score | Readers can separate preference from correctness and inspect the denominator. |
| A separate outage experiment | Pool deliberate failures with regular runs | A forced switch answers a different question from an ordinary retry. |
| Raven-1 labels stated reasons | Have the model infer intent or decide success | Readers can inspect the original sentence and compare it with observed behavior. |
| Keep the raven and put filters next to the evidence | Replace the hero or require a file upload | Visitors can explore a real pilot immediately. The same dashboard works offline for private studies. |
| Search terms based on actual integrations | Tag popular unrelated agent frameworks | SDK maintainers can find supported CLIs and see which were evaluated. |
| A comparison table and a share card with counts | A large README banner or a percentage without the sample size | Readers can inspect both denominators before drawing conclusions. |
| Standalone study and SDK guide with plain HTML links | Keep every result behind dashboard controls | A reader can share per-agent findings or a walkthrough directly, even with scripts disabled. |
| WebP hero with JPEG fallback | Serve the full photograph on every visit | The smaller download preserves the existing raven layout. |
