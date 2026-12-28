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

## Human and agent views

| Choice | Alternatives considered | Why |
|---|---|---|
| One homepage with a Humans / Agents switch and a separate plain-text guide | Separate domain or user-agent detection | Visitors can switch explicitly. Tools can read the guide without executing scripts. |
| A copyable review prompt and a separate project setup prompt | Install command as the only starting point | People can ask for a review in the same chat. Changing the project requires choosing the setup prompt. |
| Three Jinja sessions with identical final answers | Leading with a benchmark or the raw report viewer | The visible difference between an error, a recovery and a clean run explains the review. |
| Local audit first and a named full review option | Automatically submitting the latest session | The newest session might be the wrong one. People can check the selected session before sharing content. |
| Expandable reports and benchmarks with direct links | Showing every dataset and experiment on the landing page | Keep the evidence accessible without requiring a reader to interpret files. |
