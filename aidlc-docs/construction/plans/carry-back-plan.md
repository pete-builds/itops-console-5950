# Carry-back Plan: propagate Construction changes to Inception

**Stage**: CONSTRUCTION, after Code Generation (final project Step 4)
**Created**: 2026-12-16 (drafted during the U3 review; executed after the U3
code gate and Build and Test)
**Prompt followed**: "review each unit's final design files and propagate any
changes back up the chain to requirements and user stories. Make a plan for
how to do this step by step before executing."

## Changes found in the final design files

| Source | Change | Inception documents affected |
|---|---|---|
| Scope change 2026-12-15 | U4, U5, U6 and the act path dropped; read-only core built | `requirements.md` (FR-REM, FR-APR, FR-EXE, FR-FLT, FR-TRN-2, FR-EVAL, FR-LLM-2, NFR-Q-3 to Q-6, NFR-A, NFR-P-2, SEC-REQ-1 to 7, SEC-REQ-9 HTMX part), `stories.md` (US-2.x, US-3.x, US-4.1, US-5.2, US-5.5, MS-1 to MS-3) |
| U2 design | Bundled read-only demo engine replaces itops-mcp demo mode; tokens deferred | `requirements.md` section 6 and FR-TOK-1, FR-DEMO-1, FR-DEMO-2; `stories.md` US-5.1, US-5.3 |
| U2 functional design Q2 | Scoring-only mode without a key | FR-LLM-3, US-1.13 |
| U2 settings | `LLM_EVAL_MODEL`, `APPROVAL_TIMEOUT_SECS`, engine URLs and tokens removed; `LLM_TIMEOUT_SECS`, `TRANSCRIPT_DIR`, `LOG_DIR` added | US-5.6 |
| U1 functional design Q1 to Q13 | Evaluation order, zero day in stale data, vendor support from evidence, 25H2 comparison, stopped reporting counts "no patch record" as silent, unverified on non-certified classes | FR-RULE-0a to FR-RULE-8, FR-CERT-2 to FR-CERT-4 (clarifications) |
| U1 review fixes | Strict policy types, nesting refused, keys not echoed | FR-POL-1 (clarification), MS-5 |
| U3 functional design | Command syntax, read-tool allowlist, same-device rule, one session per device | FR-CHAT-1, FR-DEV-1, FR-AGT-1, new FR-AGT-7 (same-device rule) |
| U3 NFR Q1 | openai 3.x (DEV-10) | Deviation table 1.2 |
| U1 to U3 CI | SBOM and forbidden-terms check deferred | SEC-REQ-8 |

## Steps

- [x] 1. `requirements.md`: add DEV-10 (openai 3) and DEV-11 (scope change)
      and DEV-12 (bundled demo engine) to the deviation table
- [x] 2. `requirements.md`: mark each dropped requirement "Deferred (scope
      change 2026-12-15)" in place, without deleting it, so the history stays
      readable
- [x] 3. `requirements.md`: update the kept requirements listed above with
      the Construction clarifications, each citing its design source
- [x] 4. `requirements.md` section 6: state which contract items the demo
      engine implements and which are deferred
- [x] 5. `stories.md`: mark dropped stories "Deferred (scope change)";
      update US-1.13, US-5.1, US-5.3, US-5.6 acceptance criteria to match the
      built product; tick the acceptance criteria that tests prove
- [x] 6. `unit-of-work-story-map.md`: mark dropped units' stories deferred
- [x] 7. `docs/vision.md` and `docs/tech-env.md`: the final project brief
      (Step 4) asks for them to be updated when scope or technology changed,
      and both did. Add a dated "Changes after Construction" section to each
      (vision: read-only scope, what was deferred and why; tech-env: openai 3,
      no web stack in the built product, bundled demo engine, CI gates
      deferred), leaving the original text in place so the Inception record
      stays readable
- [x] 8. Check every edited document for consistency with the code
      (requirement IDs still resolve; no story claims a dropped feature)
- [ ] 9. User approval

## Execution (2026-12-16T00:11Z to 00:14Z)

Steps 1 to 8 done after the user approved the plan. Step 8 checks: every
requirement ID cited in stories.md, the story map, vision.md and tech-env.md
resolves in requirements.md; every test named in requirements.md and
stories.md exists; every removed line in requirements.md reappears rewritten
(nothing deleted); each new fact was checked against the code (settings
defaults, 0600 file modes, 8 tool calls per turn, allowlist of 8 read tools,
lock contents). One correction made during the check: DEV-11 first said no
web dependencies ship; uvicorn and websockets arrive through fastmcp, so it
now says no web framework is a direct dependency.
