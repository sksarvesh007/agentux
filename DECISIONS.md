# Design decisions

| Choice | Other options considered | Reason |
|---|---|---|
| agentux-raven distribution and agentux_raven import | agentux, raven-agentux | Existing PyPI project owns agentux. A distinct command avoids overwriting it. |
| Python 3.10+, synchronous HTTPX | asyncio first, requests, raw urllib | Familiar API, mock transport, bounded timeouts. |
| JSON reports with one-based steps | HTML-only, hosted database | Portable in CI and easy to inspect. |
| Six screen questions, conditional six-question investigation | Always call twice, one generic score | Keep the clean path cheap. Reserve four custom questions. |
| 0.70 adjustable threshold with raw evidence | Fixed letter grade, opaque composite | Confidence can be misleading. Readers can challenge findings. |
| Explicit preview and sanitized uploads | Automatic history discovery | Users choose what leaves their machine. |
| Static Pages and local report viewer | Hosted dashboard, browser API key entry | No account or server-side transcript storage. |
| Cobalt contour lines on cool paper | Dark console, gradient glass cards | The terrain suggests friction while leaving the headline clear. |
| Interactive recorded run | Fabricated charts, live paid demo | Make real output inspectable without credentials. |
