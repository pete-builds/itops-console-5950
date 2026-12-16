# itops-console

A local AI assistant that helps IT support staff bring Windows and macOS
computers up to an endpoint security baseline. The version built for the
final project is read-only: it scores each computer against the baseline,
explains why it fails, and recommends a reviewed fix, and it cannot change a
computer.

INFO 5940, Fall 2026: mid-semester milestone (AI-DLC Inception) and final
project.

| | |
|---|---|
| **Team** | Pete Stergion, NetID `ps959` (solo project, approved in writing by the course instructor on November 2, 2026) |
| **Coding agent** | Claude Code, running Claude Opus 5.5, for every stage and all code; code reviews by a separate read-only agent (see below) |
| **Methodology** | AI-DLC v1.0.1 ([release](https://github.com/awslabs/aidlc-workflows/releases/tag/v1.0.1)) |
| **LLM in the product** | Claude Opus 5.5 through the university's OpenAI-compatible AI gateway (setting `LLM_MODEL`); without a key the console runs in scoring-only mode; no offline mode (requirements DEV-1) |
| **Runs** | Locally on one laptop |
| **Final video** | [Presentation and demo on YouTube](https://www.youtube.com/watch?v=ZlcaJtBeFXw) (about 11 minutes) |
| **Peer evaluation** | None: I did a solo project, approved by the instructor, so there are no teammates and no internal peer evaluation |

### Review on a solo project

This is a solo project, approved by the instructor on November 2, 2026, so
there is no teammate to review designs or code. Before I approve each unit's
Code Generation gate, an independent reviewer reads that unit's code against
its approved design and reports findings. It never edits files. The plan was
Codex (OpenAI's coding agent), a different model from a different vendor.
Codex was at its usage limit at all three code gates, so each review was done
by a separate read-only Claude agent in a fresh context that had not written
the code. The reviews found 10 (U1), 13 (U2) and 12 (U3) issues. I requested
changes at each gate, and every accepted finding went back through the
workflow, design first and then code, as recorded in `aidlc-docs/audit.md`.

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

itops-console is an agent with tools, in a terminal chat. When the technician
picks a device, code (not the model) fetches its evidence and the rule engine
scores all seven checks as pass, fail, no data, stale or not applicable,
marking results whose source is known to be unreliable. Those scores go to
the model as fixed facts. The agent (Claude Opus 5.5, called through the
OpenAI-compatible gateway with the `openai` client in a hand-written loop, no
agent framework) then answers the technician's questions by calling read-only
MCP tools: seven per-system investigation tools (asset record, device
management, vulnerability scan, patch tool, endpoint protection, backup,
computer use) and the remediation catalog. It explains each failure from the
evidence and recommends a reviewed fix from the catalog, or says that none
exists. Code enforces the limits: only allowlisted tools, only the selected
device, a step and token budget per question, and device data passed to the
model as untrusted text so instructions hidden in it cannot steer the agent.
Every tool call and result is printed and written to an append-only
transcript. In this version the tools are served by a bundled read-only demo
engine of invented devices that stands in for itops-mcp, a governed MCP server
I own and built separately with Claude Code under my direction. Features that
depend on the LLM: the investigation, the explanations and the
recommendations. Features that deliberately do not: scoring, scope and device
identity.

This piece is the missing half of itops-mcp. The engine already separates
reading from acting and asks for approval through elicitation, but in tests on
2026-10-02 no available MCP client could carry that approval to a person: one
truncated the form and hid the targets, one did not support the protocol
revision, and the gateway dropped the approval fields. A client built for
this one job is what makes the governed design usable. That approval half
(plan, approve on a page, execute) is the next step after the course; it was
deferred from this version (see Final scope).

## Final scope

**Built.** A read-only core in three units of work: U1, the baseline core
(policy file, rule engine for seven checks, device class and status); U2,
the platform (settings, events, transcripts, logs, the MCP read client, and
a bundled read-only demo engine of 22 invented devices); and U3, the agent
and terminal chat. A technician lists or names a device, sees every check
scored with its reason, and asks the agent why it fails and what to do.

**Deferred.** When Construction started on December 15, about 25 hours
remained of a plan sized for three weeks. I cut the scope to the read-only
core, following the stakeholder's advice to start read-only and
non-dangerous and the plan's own rule that the fleet summary drops first.
Deferred: planning, approval and execution of fixes; the approval and
transcript web pages; the fleet summary; the ten-scenario evaluation; and
live integration with the itops-mcp engine, which the bundled demo engine
stands in for. The requirements and stories keep every deferred item,
marked as deferred (`aidlc-docs/inception/`).

**Measured.** 452 tests pass with 98% coverage: every rule boundary, all 22
fixture devices reaching their designed status, prompt injection through
device data, a tampered policy file, and secrets kept out of every record.
A clean clone on a second Mac ran from these instructions in 21 seconds.
A live question to the real model through the gateway
(`scripts/smoke_live.py`) was answered in 7.7 seconds, with the agent calling
two tools and citing their records. Not yet measured: the agent's accuracy,
because the evaluation suite was deferred. Full results:
`aidlc-docs/construction/build-and-test/build-and-test-summary.md`.

Out of scope, as planned: live connections to real systems (credentials
never belong near a public repository), hosting for a team, and anything that
lets the model write scripts or approve actions.

## How I worked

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

**What happened in Construction.** Construction ran on December 15 and 16.
At its start I made three decisions, recorded in `aidlc-docs/audit.md`: the
stakeholder gate before code was cleared on my own authority as a solo
project; the scope was cut to the read-only core (see Final scope); and to
fit the time left, the AI wrote its recommended answer into each design
question, and I approved or changed them at each stage gate. Every unit went
through Functional Design, NFR Requirements, NFR Design and Code Generation.
At each of the three code gates I requested changes after the independent
review (see Review on a solo project), and the unit was approved only after
the fixes passed. Build and Test ran on the real code, and a fresh-machine
run of these instructions on a second Mac replaced the teammate check the
course asks for. Changes were then carried back to the requirements, user
stories, vision and technical environment documents.

## The engineering system this run sat inside

I did not start this project from a blank prompt. Since January 2026 I have
built my own system for working with coding agents, in a private workspace
of about 3,700 commits. AI-DLC ran inside it. Its main parts:

- **House rules the agent loads every session.** Verify before calling
  anything done. Never claim "clean" without a control that proves the check
  can fail. Code an agent writes carries a higher bar than code I write,
  because there is more of it than I can read.
- **Hooks that enforce what a written rule cannot.** 13 hook scripts run on
  the agent's own actions. One refuses to end a turn until every repository
  the turn edited passes its own CI's fast checks. One flags an em dash in
  new prose the moment it is written.
- **A verification standard** with four tiers, V0 to V3. Anything public or
  irreversible is graded by a separate agent in a fresh context.
- **A validator for the system itself:** 22 deterministic checks, including
  that each hook still blocks what it claims to block.

What that put in this repository: CI with lint, format, strict types, tests
with a coverage floor, a dependency audit and a full-history secret scan, on
Actions pinned to commit SHAs; architecture tests that each carry a
planted-violation control; Hypothesis property tests; a planted secret to
prove the secret scan can fail; an independent reviewer at every code gate;
a fresh-machine run; and a context reset at the U3 gate that resumed from
`aidlc-docs/aidlc-state.md`.

So when I approved the AI's recommended answers in Construction, that was a
decision about time, not depth. Every answer still had to pass the same
gates. Evidence for each claim: [docs/engineering-workflow.md](docs/engineering-workflow.md).

## Repository layout

| Path | What it is |
|---|---|
| `README.md` | This overview |
| `docs/vision.md` | AI-DLC input: what is being built, for whom, MVP in and out, open questions |
| `docs/tech-env.md` | AI-DLC input: stack, local deployment, testing, prohibited libraries, security, example code |
| `docs/engineering-workflow.md` | The engineering system this project was built inside, with evidence in this repository for each practice |
| `CLAUDE.md` | AI-DLC v1.0.1 core workflow rules for Claude Code (a copy of `core-workflow.md`) |
| `.aidlc-rule-details/` | AI-DLC v1.0.1 rule details |
| `aidlc-docs/` | Everything AI-DLC generates, including `audit.md` and `aidlc-state.md` |
| `itops_console/` | The console: `baseline/` (U1 rule engine and policy), `mcp/` and the platform modules (U2), `agent/` and `chat/` (U3) |
| `demo_engine/` | The bundled read-only demo engine: 22 invented devices behind MCP tools |
| `policy/baseline.example.yaml` | The baseline policy, as data |
| `tests/` | Unit, MCP, agent and architecture tests |
| `scripts/smoke_live.py` | One live question to the real model through the gateway (needs a key) |

No API keys or other secrets are committed. Local settings live in `.env`,
which is gitignored.

## Run the product

The console runs on one laptop (macOS, Linux or Windows) against a bundled
demo engine of 22 invented devices. Nothing it does can change a computer.

**1. Install.** You need git and [uv](https://docs.astral.sh/uv/getting-started/installation/);
uv installs Python 3.12 itself. On NixOS, uv is not installed by default:
start with `nix shell nixpkgs#uv`. uv's own Python 3.12 runs there through
nix-ld (`programs.nix-ld.enable = true;`), which is how this was tested.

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
