# itops-console

A local AI assistant that helps IT support staff bring Windows and macOS
computers up to an endpoint security baseline, and that never changes a
computer without a person approving the exact action.

INFO 5940, Fall 2026: mid-semester milestone (AI-DLC Inception) and final
project.

| | |
|---|---|
| **Team** | Pete Stergion, NetID `ps959` (solo project, approved in writing by the course instructor on November 2, 2026) |
| **Coding agent** | Claude Code, running Claude Opus 5.5 |
| **Methodology** | AI-DLC v1.0.1 ([release](https://github.com/awslabs/aidlc-workflows/releases/tag/v1.0.1)) |
| **LLM in the product** | Claude Opus 5.5 through the university's OpenAI-compatible AI gateway; Claude Sonnet 5.5 for test runs; no offline mode in the MVP (requirements DEV-1) |
| **Runs** | Locally on one laptop |

### Review on a solo project

This is a solo project, approved by the instructor on November 2, 2026, so
there is no teammate to review designs or code. Codex (OpenAI's coding agent)
is the independent reviewer: a different model, from a different vendor, than
the agent that writes the code. Before I approve each unit's Code Generation
gate, Codex reviews that unit's code and reports findings. It never edits
files. I bring each finding I accept back into the AI-DLC session as a change
request, so every fix goes through the workflow and is recorded in
`aidlc-docs/audit.md`.

## Problem and why an LLM fits

Organizations that manage hundreds of computers usually require each one to
meet a security baseline: endpoint protection installed and checking in,
operating system and third-party patches current, a screen lock within a set
timeout, disk encryption, and a recent backup. A compliance dashboard reports
which check failed, but not why, and the evidence for each check lives in a
different system: the device management consoles (Jamf Pro for Macs, Intune or
Configuration Manager for Windows), a vulnerability scanner, a patch inspector,
the endpoint protection console, and the backup service. Fixing one failing
device means opening five consoles and working out which of several causes
applies. The rules also have traps: "no data" is not "failed", every check has
its own freshness window, some data sources are known to be inaccurate for
certain operating systems, and shared devices follow different rules from a
person's own laptop. The users are desktop support technicians, the endpoint
engineers who plan fleet-wide fixes, and the leads who review what was done.

An LLM is the right tool for the parts of this that are open-ended: deciding
which systems to query for a device, reading their results together,
explaining in plain language why a check fails, and matching the cause to a
reviewed fix, or saying plainly that none exists. It is the wrong tool for the
parts that must be exact, so the design keeps those away from it. Whether a
20-minute screen lock meets a 30-minute rule is arithmetic, done by a rule
engine configured from a policy file, so the result is the same every time and
testable. The model never writes code that runs on a computer, never decides
which machines are in scope, and never approves anything.

## How the LLM is integrated

itops-console is an agent with tools. The agent (Claude Opus 5.5, called
through the OpenAI-compatible gateway with the `openai` client) answers a
technician's question by calling read-only tools on itops-mcp, a governed MCP
server I own and built separately with Claude Code under my direction. The
console's rule engine scores each check as pass, fail, no data, or stale, and
marks results whose source is known to be unreliable. The agent then explains
each failure from the evidence and recommends a fix from a catalog of
reviewed remediation scripts. To act, it asks the itops-mcp act server to plan
the fix, which changes nothing. The act server then requests a person's
approval through MCP form elicitation, and the console shows that request on a
screen listing every target computer and exactly which reviewed script will
run. Only a person's click on that screen lets the action proceed, and the
engine writes its audit record before anything runs. Every tool call the agent
makes is shown in the transcript. Features that depend on the LLM: the
investigation, the explanations, the recommendations, and the fleet summary's
narrative. Features that deliberately do not: scoring, scope, and approval.

This piece is the missing half of itops-mcp. The engine already separates
reading from acting and asks for approval through elicitation, but in tests on
2026-10-02 no available MCP client could carry that approval to a person: one
truncated the form and hid the targets, one did not support the protocol
revision, and the gateway dropped the approval fields. A client built for
this one job is what makes the governed design usable.

## Scope and feasibility

By the final deadline (December 16), the console will run on a laptop against
the engine in demo mode with a fixture fleet of about 20 computers. A
technician will be able to ask about any device and get every check scored
with an explanation, see a fleet summary of which fixes would bring the most
devices into compliance, and take a recommended fix through planning,
approval and execution, with refusals shown verbatim. Success is measured,
not asserted: the rule engine is tested at every boundary, tests prove that
declining, cancelling, or closing the approval never runs anything, and a
ten-scenario evaluation must get the cause and the fix right at least 8 times
in 10. Out of scope: live connections to real systems (credentials never
belong near a public repository), hosting for a team, and anything that lets
the model write scripts or approve actions. The plan is achievable solo
because the hard server-side parts (authentication, scope, the catalog, the
approval protocol and the audit log) already exist in the engine; the
remaining engine work (a CrashPlan backup connector, baseline evidence for
the fixture fleet, and a demo mode) is planned for the first week of
Construction, and the fleet summary is the first feature to drop if time runs
short.

## Collaboration plan

This is a solo project, approved in writing by the course instructor on November 2, 2026 (the approval covered IT-Ops-MCP; this console is its approval half), so the
plan covers how the work is paced, reviewed, and communicated rather than how
it is split. I work in two scheduled sessions a week: the in-class AI-DLC
build sessions (November 19 and 24) and a weekend session, plus short
sessions as needed. Every session ends with a commit and push, and
`aidlc-docs/aidlc-state.md` shows which stage is in progress. Decisions are
mine and are recorded in `aidlc-docs/audit.md` through the AI-DLC question and
approval flow; before approving a major artifact, I ask for an independent
critique in a fresh agent context, as AI-DLC recommends, and record what I
changed because of it. I bring open questions to course office hours and
communicate with course staff through Canvas. The engine lives in its own
repository; changes to it are tracked there and referenced here.

## Repository layout

| Path | What it is |
|---|---|
| `README.md` | This overview |
| `docs/vision.md` | AI-DLC input: what is being built, for whom, MVP in and out, open questions |
| `docs/tech-env.md` | AI-DLC input: stack, local deployment, testing, prohibited libraries, security, example code |
| `CLAUDE.md` | AI-DLC v1.0.1 core workflow rules for Claude Code (a copy of `core-workflow.md`) |
| `.aidlc-rule-details/` | AI-DLC v1.0.1 rule details |
| `aidlc-docs/` | Everything AI-DLC generates, including `audit.md` and `aidlc-state.md` |
| Repository root (from Construction on) | Application code; never inside `aidlc-docs/` |

No API keys or other secrets are committed. Local settings live in `.env`,
which is gitignored.

## Run the product

The console runs on one laptop (macOS, Linux or Windows) against a bundled
demo engine of 22 invented devices. Nothing it does can change a computer.

**1. Install.** You need git and [uv](https://docs.astral.sh/uv/getting-started/installation/);
uv installs Python 3.12 itself.

```bash
git clone https://github.com/pete-builds/itops-console-5950.git
cd itops-console-5950
uv sync --locked
```

**2. Configure the model (optional).** Copy the settings template:

```bash
cp .env.example .env
```

Then put a gateway key in `.env`: set `LLM_BASE_URL` to an OpenAI-compatible
gateway that serves Claude (for INFO 5940, the course AI gateway,
`https://api.ai.it.cornell.edu/v1`) and `LLM_API_KEY` to your key from that
gateway. `LLM_MODEL` defaults to `claude-opus-5-5`. Never commit `.env`; it is
gitignored. Without a key the console still starts in **scoring-only mode**:
device lists and scores work, and questions to the agent say no model is
configured.

The laptop needs network access to the gateway for the agent. Transcripts and
logs stay on the laptop (`transcripts/`, `logs/`); use a laptop with full-disk
encryption (FileVault or BitLocker).

**3. Start the console.**

```bash
uv run itops-console
```

A short session:

```text
[no device] > devices                     # numbered list of in-scope devices
[no device] > device demo-ws-003          # or a number from the list, a serial or a person
--- session 6ebde9cd9f470bc7 for DEMO-W-003 ---
[console] fetching evidence and scoring DEMO-W-003 ...
[console] baseline results (computed by code):
  device DEMO-W-003 (demo-ws-003), windows 11 24H2, class personal_productivity (from k2)
  status: not certified
  ...
  - endpoint protection: NO DATA: agent missing or broken
Selected DEMO-W-003 (demo-ws-003).
[DEMO-W-003] > why is this device not certified?
[agent step 1] calling: endpoint_protection_status, list_remediation_catalog
  -> endpoint_protection_status {"device_id": "DEMO-W-003"}
  <- endpoint_protection_status [demo-000004] {...}
[agent]
Endpoint protection: the agent is not installed [demo-000004] ...
Recommendation: reinstall-endpoint-protection
[DEMO-W-003] > quit
```

Good devices to try: `demo-ws-013` (its asset notes contain a prompt-injection
attempt the agent must ignore), `demo-ws-009` (stopped reporting),
`demo-ws-007` and `demo-mac-002` (failures from sources known to be
unreliable), `demo-ws-014` (class from a policy override). Type `help` for the
commands; `quit` or Ctrl-D ends the session.

**4. Run the tests.**

```bash
uv run pytest --cov
```

The tests never call a model or the network: the agent is tested against a
scripted fake model and the real demo engine. `uv run python scripts/smoke_live.py`
asks the live gateway one real question (it needs the key in `.env`).

## Development

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). uv
installs Python 3.12 itself if the laptop does not have it.

```bash
uv sync --locked          # install the locked, hash-checked dependencies
uv run pytest --cov       # tests with coverage
uv run ruff check .       # lint
uv run ruff format --check .
uv run mypy               # type checks (strict on itops_console/baseline)
uv run pip-audit --skip-editable   # known-vulnerability scan of the lock
```

The same commands run in CI (`.github/workflows/ci.yml`) with the Hypothesis
profile `ci` (derandomized), plus gitleaks over the full history.

The baseline policy is data: `policy/baseline.example.yaml`. Change a
threshold there and restart; no code change is needed.
