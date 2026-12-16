# AI-DLC State Tracking

## Project Information
- **Project Name**: itops-console
- **Project Type**: Greenfield
- **Start Date**: 2026-11-17T19:05:00Z
- **Current Stage**: CONSTRUCTION complete (Build and Test approved 2026-12-16T00:08Z). Fresh-machine test, carry-back and README pass done; README approved. Live gateway smoke test passed 2026-12-16. Open: video. See "Resume note" below.
- **AI-DLC Version**: v1.0.1
- **Rule Details Directory**: `.aidlc-rule-details/`

## Workspace State
- **Existing Code**: No
- **Programming Languages**: None yet (Python 3.12 planned, per `docs/tech-env.md`)
- **Build System**: None yet (uv planned, per `docs/tech-env.md`)
- **Project Structure**: Empty (documentation and AI-DLC rules only)
- **Reverse Engineering Needed**: No
- **Workspace Root**: /Users/ps959/code/itops-console

## Input Documents
- `docs/vision.md`: product vision, MVP in and out, risks, eight open questions
- `docs/tech-env.md`: local deployment, stack, prohibited libraries, security, testing, example code

## Code Location Rules
- **Application Code**: Workspace root (NEVER in aidlc-docs/)
- **Documentation**: aidlc-docs/ only
- **Structure patterns**: See code-generation.md Critical Rules

## Extension Configuration
| Extension | Enabled | Decided At |
|---|---|---|
| Security Baseline | Yes (Q29 = A) | Requirements Analysis |
| Resiliency Baseline | No (Q30 = B) | Requirements Analysis |
| Property-Based Testing | Partial (Q31 = B: enforced rules PBT-02, 03, 07, 08, 09; others advisory) | Requirements Analysis |

## Stage Progress
### 🔵 INCEPTION PHASE
- [x] Workspace Detection (2026-11-17)
- [-] Reverse Engineering (skipped: greenfield)
- [x] Requirements Analysis (approved 2026-11-19)
- [x] User Stories (approved 2026-11-19)
- [x] Workflow Planning (approved 2026-11-19 after one Request Changes)
- [x] Application Design (approved 2026-11-24)
- [x] Units Generation (approved 2026-11-24)

### Units of work (build order; see `aidlc-docs/inception/application-design/unit-of-work.md`)
- [-] Risk spike S-1 (fastmcp elicitation) - DROPPED 2026-12-15 (approvals out of scope); S-2 (gateway tool calling) folded into U3's live smoke test in Build and Test
- [x] U1 Baseline core (2026-12-16)
- [x] U2 Platform and engine integration (read path and bundled demo engine) (2026-12-16)
- [x] U3 Agent and terminal chat (read-only) (2026-12-16)
- [-] U4 Web and approval page - DROPPED 2026-12-15
- [-] U6 Scenario suite - DROPPED 2026-12-15
- [-] U5 Fleet summary - DROPPED 2026-12-15 (FR-FLT-6)

### Workflow change (2026-12-15)
Construction scope cut to a read-only core by the user (audit.md "Session Resume - User answers"). Detail: `aidlc-docs/inception/application-design/unit-of-work.md`, section "Workflow change: Construction scope". Answer mode for Construction: recommended answers in every [Answer]: tag, approved or changed by the user at each stage gate.

### Per-unit stage progress
- U1: [x] Functional Design  [x] NFR Requirements  [x] NFR Design  [x] Code Generation plan  [x] Code Generation (approved 2026-12-16 after 10 review fixes)
- U2: [x] Functional Design  [x] NFR Requirements  [x] NFR Design  [x] Code Generation plan  [x] Code Generation (approved 2026-12-16 after 13 review fixes)
- U3: [x] Functional Design  [x] NFR Requirements  [x] NFR Design  [x] Code Generation plan  [x] Code Generation (approved 2026-12-16 after 12 review fixes)

### 🟢 CONSTRUCTION PHASE
- [x] Functional Design - EXECUTE (per unit; U1, U2, U3 done)
- [x] NFR Requirements - EXECUTE (per unit, light; U1, U2, U3 done)
- [x] NFR Design - EXECUTE (per unit; U1, U2, U3 done)
- [-] Infrastructure Design - SKIP (local only, no cloud)
- [x] Code Generation - EXECUTE (stakeholder gate cleared 2026-12-15; U1, U2, U3 done)
- [x] Build and Test (EXECUTE): all checks run 2026-12-16T00:05Z, approved 2026-12-16T00:08Z; live gateway smoke test still open (no key) (then: fresh-machine README test on a second machine, per the user 2026-12-15)

### 🟡 OPERATIONS PHASE
- [ ] Operations (placeholder)

## Session Notes (Requirements Analysis)
- **Answer mode**: at the user's request, questions are asked in the chat one at a time (the user may dictate answers by voice). Each answer is written into its `[Answer]:` tag in `aidlc-docs/inception/requirements/requirement-verification-questions.md`, which remains the record, and logged in `audit.md`.
- **Free-form answers**: match to an option, read the interpretation back, and ask short lettered follow-ups (for example "1 A, 2 B") when anything is ambiguous or contradicts an earlier answer.
- **Public repository**: redact internal URLs, hostnames and other organization-private details before writing user input to `audit.md` or any committed file; say so when doing it.
- **Gate before any code**: the user must check in with a named stakeholder before any code is written (console or engine). Do not start Code Generation Part 2 until the user confirms that check-in. (Name kept out of this public repository.) Status 2026-11-17: the stakeholder agreed to a call. UPDATE 2026-11-19: the call was held 2026-11-18 (proof of concept and demo agreed; start read-only and non-dangerous; see audit.md). Whether the gate is cleared is still the user's call; ask before Code Generation Part 2. He said another engineer is building a base template for the team's agent-core MCP servers, not ready yet. The project serves two goals: a class project (INFO 5940) and a contribution to the production rollout.
- **Risk to carry into requirements.md**: the engine's new connectors and evidence tool may have to follow the forthcoming agent-core MCP template, with timing unknown. The console depends only on the MCP tool contract and recorded responses (Q14 = A), which insulates it. Topics for the call: build against the current itops-mcp or wait for the template; who builds the connectors; whether the class demo can run on fixtures alone.
- **Resolved decision (2026-11-19)**: class project keeps the real-engine plan (Q14 = A); the stakeholder check-in gates all code. Q15 = A. Q16 = A. Q17 = A. Q18 = A. Q19 = A. Q20 = B (device list from the read server plus free text; code-side identity resolution). Q21 = C (assumption confirmed). Q22 = A. Q23 = B. Q24 = drop offline mode (gateway-only Claude; deviation from vision feature 13 and tech-env Ollama row). Q25 = N/A, Q26 resolved by Q24 (gateway path only). Q27 = A. Q28 = A. Q29 = A, Q30 = B, Q31 = B. requirements.md generated; awaiting approval. Next: User Stories (three personas, user-facing).
- **Session 2026-11-24**: Application Design (Q6-Q9 = A) and Units Generation (Q1-Q5 = A) completed and approved; Inception complete. Questions were answered through multiple-choice dialogs; each answer is in its `[Answer]:` tag and in audit.md.
- **Last updated**: 2026-12-16T00:17:33Z

## Resume note (2026-12-16, context reset after the U3 code gate)

**Where things stand**
- Construction scope: read-only core (U1, U2 slimmed plus bundled demo engine, U3); U4, U5, U6 dropped 2026-12-15 (see "Workflow change").
- U1, U2, U3: every stage approved. Code, tests (452 passing, 98% coverage) and CI are on main.
- Answer mode for every remaining stage: recommended answers in each plan file's [Answer]: tags; the user approves or changes them at the gate. Log every user input verbatim in audit.md.
- Code review before each code gate: Codex (`codex exec --sandbox read-only`) if its usage limit has reset (it reset at 20:16 local on 2026-12-15); otherwise an independent fresh-context read-only reviewer. Findings go to the user at the gate; accepted findings are fixed design first, then code (README "Review on a solo project").

**Next: Build and Test approval.** Steps 1 and 2 below are DONE (2026-12-16T00:05Z): `build-and-test-summary.md` holds the real results (452 passed, 97.98% coverage, all performance and security checks pass). Step 3 is still blocked on the gateway key. The step list stays for reference.

**Build and Test steps** (`.aidlc-rule-details/construction/build-and-test.md`)
1. Instruction files are already drafted in `aidlc-docs/construction/build-and-test/`: build, unit, integration (6 scenarios), performance, security. Review them against the code, then run every instruction and record the real numbers.
2. Write `build-and-test-summary.md` with the real results only, including anything that fails or could not run.
3. Live gateway smoke test (risk S-2, integration scenario 5): `uv run python scripts/smoke_live.py`. BLOCKED until the user creates `.env` with `LLM_BASE_URL` and `LLM_API_KEY` (the user said 2026-12-16 they do not have it yet). If still missing, record "not run: no gateway key" in the summary. The demo video needs the key for the agent.
4. Stop after Build and Test approval. Do not continue to Operations (final project brief).

**After Build and Test**
5. DONE 2026-12-16T00:10Z (cypher, 21 s, 452 passed; README sample session fixed). Fresh-machine README test (user request 2026-12-15): on a second machine (cypher or the NixOS box), clone, `uv sync --locked`, run the tests and the demo from the README alone; fix anything missing through the workflow.
6. DONE, approved 2026-12-16T00:14Z. Carry-back (final project Step 4): execute `aidlc-docs/construction/plans/carry-back-plan.md` after the user approves it (requirements, stories, story map, and a dated "Changes after Construction" section in docs/vision.md and docs/tech-env.md).
7. DONE, approved. README: final pass for every Step 5 item (names and NetID, agent and AI-DLC version, the four overview areas, run instructions).

**Deadline**: final submission Wed 2026-12-16 23:59 America/New_York (repo link and video link on Canvas).

## Resume note (2026-12-16T00:25Z, handoff to a session on cypher)

The work laptop session ended here. Items 5, 6 and 7 above are done and
approved. Construction is complete; Operations is NOT started (keep it that
way: the brief requires it). Everything is pushed (231caa2 and later).

**Done in the handoff session**
- NixOS recording machine verified (audit.md, "User request: NixOS recording
  machine"): `cd ~/code/itops-console-5950 && nix shell nixpkgs#uv`, then the
  README commands. 452 passed there. No `.env` there yet.
- Video run sheet and spoken transcript: in the ai-cli-workspace repo,
  `Cornell/AI-Hub/INFO-5940/notes/2026-12-16-final-video-runsheet.md` and
  `...-final-video-transcript.md` (pushed from the work laptop; pull first).

**Open, in order**
1. README section on the user's own agentic workflow (user request, quoted
   verbatim in audit.md). Goal: a grader, human or AI, reading this repo
   should see that the AI-DLC run sat inside the user's own engineering
   system built over about 12 months, and that choosing the recommended
   answers in Construction was a time decision backed by that system, not a
   lack of depth. Rules:
   - Ground every claim in a file. Read the workspace's `CLAUDE.md`,
     `.claude/verification.md`, `.claude/hooks/`, `.claude/skills/`,
     `.claude/validate.py` and `docs/repo-chores.md`. "12 months" is the
     user's own figure; the workspace's first commit is 2026-01-20.
   - Show what touched THIS project, with evidence in this repo: CI (ruff,
     format, mypy, pytest with a coverage floor, pip-audit, gitleaks, SHA-pinned
     Actions); architecture tests with planted-violation controls; Hypothesis
     properties; an independent reviewer at every code gate (10, 13, 12
     findings); a fresh-machine run; a planted-secret control for the secret
     scan; the user's prose hook that blocked em dashes in these very docs;
     the context reset at the U3 gate that resumed from this file.
   - The workspace repository is PRIVATE and this repository is public. Name
     no private repository, hostname, IP address, client, account or token.
     Describe the system (counts, rule names, what each hook enforces); do not
     link it.
   - It is first-person writing in the user's voice: draft it, then show the
     user before committing (house rule). Under about 300 words in the
     README; a longer `docs/engineering-workflow.md` is fine if the README
     links it.
   - Log the change in audit.md like every other change, then commit and push.
2. One README line for NixOS: uv is not on NixOS by default; `nix shell
   nixpkgs#uv` works because nix-ld runs uv's Python (verified above).
3. Gateway key: when the user creates `.env`, run
   `uv run python scripts/smoke_live.py`, record the result in
   build-and-test-summary.md (scenario 5 and the 60 s target), audit.md, the
   README "Measured" paragraph and requirements section 7 (risk S-2). Then the
   user does a practice run of the transcript's demo and adjusts the agent
   lines to what the model really says.
4. Timestamps: take every audit timestamp from `date -u`. Earlier estimated
   timestamps drifted ahead of the clock (see audit.md).

**Status (2026-12-16T00:34:57Z, cypher session)**
- Item 1 DONE, committed b057a12: README section "The engineering system
  this run sat inside" and `docs/engineering-workflow.md`. The user approved
  committing BEFORE reading it and reviews it on 2026-12-16; any requested
  changes come back through audit.md.
- Item 2 DONE: NixOS line in README "Run the product", step 1.
- Item 3 DONE (2026-12-16T15:12:34Z, NixOS workstation): the user created `.env`;
  `smoke_live.py` passed (scenario 5, risk S-2 closed for `claude-opus-5-5`,
  7.7 s). Recorded in build-and-test-summary.md, audit.md, README "Measured"
  and requirements section 7. Practice run of the demo is next.
- Codex review (2026-12-16T01:20:21Z): UNAVAILABLE. One read-only run of
  `itops_console/` and `demo_engine/` against the approved designs was
  refused at the usage limit before reading any file; the next reset is
  2026-12-19 08:24, after the deadline, so the allowed retry was not spent.
  No findings exist. The README's account (three fresh-context Claude
  reviews, Codex at its limit) stays accurate. See audit.md.
