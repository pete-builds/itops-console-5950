# NFR Design Plan: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Design (U1)
**Created**: 2026-12-15
**Inputs**: U1 NFR requirements and tech-stack decisions (approved
2026-12-15), U1 functional design

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved NFR requirements
- [x] 2. Evaluate the five mandatory categories against U1's evidence
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-design-patterns.md`
- [x] 5. Generate `logical-components.md`
- [x] 6. User approval at the gate (2026-12-15, "approved, continue to code generation")

## Category evaluation

| Category | Applies? | Evidence |
|---|---|---|
| Resilience patterns | No | U1 makes no external call that can fail; Resiliency Baseline disabled (Q30 = B). Errors are programming errors or a bad policy file, which stops startup (FR-POL-1) |
| Scalability patterns | No | U1-NFR "Not applicable" table: about 20 devices, one process |
| Performance patterns | Lightly | U1-NFR-5 (5 ms per device) is met by plain loops; Q1 below |
| Security patterns | Yes | U1-NFR-6, 7: validation at the boundary, immutability |
| Logical components | Yes, without infrastructure | No queues, caches or circuit breakers; components are modules and test fixtures (Q3) |

## Questions

### Q1. Caching scored results
A) No caching: scoring is pure and cheap; U2 re-scores on every request,
   so results always reflect the current time
B) Cache reports per device for a few minutes
C) Other

[Answer]: A (recommended, approved at the gate). A cached report could show
"pass" after a freshness window has closed.

### Q2. Where validation happens
A) Only at the edges: the policy file (pydantic boundary model in
   `policy.py`) and engine evidence (U2's adapter). Inside `baseline/`,
   frozen dataclasses are trusted and never re-validated
B) Validate inside every rule function
C) Other

[Answer]: A (recommended, approved at the gate). "Parse, don't validate":
rule functions stay short and fully branch-covered.

### Q3. How the rule functions are organized
A) One function per check with an identical signature
   `(evidence | None, rule, ctx, now) -> CheckResult`, registered in a
   fixed table keyed by `CheckName`; `score_device` loops over the table
B) One class per check
C) Other

[Answer]: A (recommended, approved at the gate). The table makes "exactly
seven results" (TP-1) structural, and adding a check is one entry.

### Q4. How architecture rules are enforced
A) Tests in `tests/architecture/` parse each module with `ast` and fail on a
   forbidden import or call, with a control test proving each rule catches a
   planted violation
B) An import-linter tool
C) Other

[Answer]: A (recommended, approved at the gate). No extra dependency, and
the control proves the check can fail.
