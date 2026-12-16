# The engineering system behind this project

This project was built with Claude Code under AI-DLC v1.0.1. AI-DLC set the
stages and the gates. Around it sat an engineering system I have built for
working with coding agents since January 2026: a private workspace of about
3,700 commits that holds my rules, hooks, skills and verification standard.
The workspace is private, so this page describes it rather than linking it.
Every claim about this repository points to a file you can open here.

## Why it matters for how this project was graded

At the start of Construction about 25 hours remained of a plan sized for
three weeks. I had the AI write its recommended answer into every design
question, and I approved or changed them at each stage gate
(`aidlc-docs/audit.md`, "Answer mode for Construction"). That was a
decision about time. It was safe to make because the answers did not have
to be trusted on their own: each one had to survive the gates below before
its unit was approved, and at all three code gates an independent review
sent work back.

## The system

**House rules.** One instruction file loads at the start of every session.
The rules that shaped this project:

- Verify before declaring done, at the lowest tier that fits.
- A claim of absence ("clean", "no findings") always needs a control that
  proves the check can fail, because a clean report and a broken check look
  identical.
- Code an agent writes carries a higher bar than code I write by hand. The
  agent produces more code than I can read, so the load-bearing gates must
  scale with volume: lint, tests, type checks, and secret and dependency
  scans in CI.
- A fix leaves behind the test that would have caught its bug. A fix with
  no test is a repair, not a ratchet.
- Judgment becomes machinery: a lesson that keeps getting missed moves out
  of the written rules and into a script or a hook.

**Hooks.** A written rule only holds when the model follows it, so the rules
that must never be skipped are enforced by 13 hook scripts that run on the
agent's own actions. Among them:

- a guard that blocks a push that would report success while sending
  nothing;
- a stop gate that refuses to end a turn until every repository the turn
  edited passes its own CI's fast checks (lint, format, type check), read
  live from that repository's CI file;
- a prose check that flags an em dash in new text the moment it is written;
- a config check that validates workflow, compose and server config files on
  every edit;
- logging for every blocked action and every wait on a human, so a stalled
  run leaves a record.

**A verification standard.** Four tiers. V0 is no check. V1 is one command
with its raw output. V2 adds a control that proves the check can fail, and
it is required for any claim that something is clean or that a gate is in
place. V3 is a separate agent in a fresh context grading the work against a
rubric, for anything public, irreversible or touching credentials. The
standard also says the control for a test suite is a mutation, not a green
run: break the code on purpose and confirm a test fails.

**A validator for the system.** One script runs 22 deterministic checks on
the rules, hooks and skills and exits non-zero on any failure. It checks, for
example, that every agent file carries a complete verification block, that
the house writing rule holds, and that each hook still blocks what the rules
say it blocks.

**Skills and agents.** 21 skills and 42 agent definitions, each with its own
known failure modes and its own verification block.

**Repository chores.** A written standard for the maintenance every one of
my public repositories needs: dependency bumps, lockfile recompiles, Actions
pinned to commit SHAs, and checks for config drift.

## What it put in this repository

| Practice from the system | Evidence in this repository |
|---|---|
| CI gate in the first change | `.github/workflows/ci.yml`: ruff lint and format, mypy (strict on `itops_console/baseline`), pytest with coverage, pip-audit, and gitleaks over the full history. Added in U1's first code generation (`aidlc-docs/audit.md`). |
| Coverage floor | `pyproject.toml`: `fail_under = 85`. Measured: 452 tests, 98% coverage (`aidlc-docs/construction/build-and-test/build-and-test-summary.md`). |
| Actions pinned to commit SHAs | Every `uses:` line in `.github/workflows/ci.yml` names a full SHA, with the version in a comment. |
| Every check has a control | `tests/architecture/`: each architecture rule (B1, B2, B4, B6, B7, B8, B9) has a test that plants a violation and confirms the check catches it. 116 pass. |
| A suite's control is a mutation | U1: a planted boundary bug was caught by 3 tests. U2: reverting one review fix made its new test fail. U3: removing a fix made its new tests fail (`aidlc-docs/audit.md`). |
| Property tests | 17 Hypothesis properties across 6 test files; CI runs the derandomized `ci` profile. |
| Clean secret scan needs a control | A fake key planted in a throwaway repository: gitleaks reported "leaks found: 2" and exited 1 (`build-and-test-summary.md`, Security). |
| A separate agent grades the work | An independent read-only reviewer at each code gate found 10, 13 and 12 issues; each went back through design, then code (README, "Review on a solo project"). |
| A fix leaves its test behind | Each unit's code summary lists every accepted review finding with its design change, its fix and the test that covers it (`aidlc-docs/construction/*/code/code-summary.md`). |
| Prove it on a machine that never saw it | A fresh clone on a second Mac ran the README alone: 452 passed, 21 seconds (`aidlc-docs/audit.md`, "Fresh-machine README test"). |
| State lives in files, not in a session | A deliberate context reset at the U3 gate; the next session resumed from `aidlc-docs/aidlc-state.md` and ran Build and Test (`aidlc-docs/audit.md`). |
| House writing rule | The only em dashes in `aidlc-docs/` sit inside the opt-in questions AI-DLC itself supplies, copied word for word from `.aidlc-rule-details/extensions/`. |
