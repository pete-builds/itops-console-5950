# Business Logic Model: U1 Baseline core

**Stage**: CONSTRUCTION: Functional Design (U1)
**Stories**: US-1.3 to US-1.10, US-5.4, MS-5

## The one entry point

`score_device(evidence, policy, now) -> DeviceReport` scores one device in
one pure call. U2's scoring service fetches the evidence, reads the clock
and calls it; U3 hands the report to the model as fixed facts. The model
never decides an outcome (FR-AGT-1, LLM09).

```
score_device(evidence, policy, now)
  1. now must be timezone-aware UTC            -> else ValueError
  2. evidence.tdx_status != active              -> report(status=clean_up, results=())
  3. resolve_device_class(id, k2, tdx, policy.class_overrides)
       none                                     -> report(status=cannot_score_class_unknown)
  4. ctx = DeviceContext(id, os, os_version, class)
  5. for each check in CheckName order:
       result = evaluate_<check>(evidence.<check>, policy.<rule>, ctx, now)
       result = apply_unreliable_source(result, ctx, policy.unreliable_sources)
  6. status  = device_status(class, results, policy)
  7. stopped = is_stopped_reporting(results)
  8. return DeviceReport(..., status, stopped, results, scored_at=now)
```

### Text alternative
Scoring first checks that the time given is in UTC. A device that TDX does
not list as active is put on the clean-up list without scoring. A device
with no class from the policy override, K2 or TDX cannot be scored. Every
other device has all seven checks evaluated in a fixed order, each failure
from a known-unreliable source relabeled "unverified", then one status and
the stopped-reporting flag computed from the results.

## Policy loading

`parse_policy(text)` runs once at startup (U2's composition root reads the
file). Steps: size check, `yaml.safe_load`, pydantic boundary model with
`extra="forbid"` and limits (P1 to P4), conversion to the frozen `Policy`.
Any problem stops startup with `PolicyError.reason` (FR-POL-1). Changing a
threshold is a file edit and a restart, never a code change (FR-POL-3,
US-5.4).

## Testable properties (PBT-01; enforced rules PBT-02, 03, 07, 08, 09)

| ID | Property | Kind |
|---|---|---|
| TP-1 | Every result's outcome is one of the six allowed values, and every report has exactly seven results or none | Invariant (PBT-03) |
| TP-2 | A non-certified class is never `certified` or `certified_pending_verification` | Invariant |
| TP-3 | Screen lock is always `not_applicable` for non-certified classes | Invariant |
| TP-4 | Any `fail`, `no_data` or `stale` result means the status is not `certified`, `certified_pending_verification` or `hygiene_met` | Invariant |
| TP-5 | Moving a report's timestamp further into the past never turns `stale` into `pass` (monotonic freshness) | Invariant |
| TP-6 | `unverified` appears only where the policy lists the source as unreliable for that OS | Invariant |
| TP-7 | `parse_policy(dump_policy(p)) == p` | Round trip (PBT-02) |
| TP-8 | Scoring is deterministic: same evidence, policy and `now` give an equal report | Invariant |
| TP-9 | A device not active in TDX always has status `clean_up` and no results | Invariant |

Generators for evidence, policies and devices live in
`tests/support/strategies.py` (TST-PBT-4); CI uses a fixed-seed Hypothesis
profile and prints the seed on failure (PBT-08). Example-based tests pin
every boundary in `business-rules.md` (TST-PBT-5).

## Misuse story MS-5 (tampered policy file)

| Attempt | Result |
|---|---|
| YAML tag that constructs a Python object | Refused by `safe_load` (P1) |
| Unknown key, for example `skip_all_checks: true` | Refused, key path named (P2) |
| Window of 0 or 100,000 days | Refused, limit named (P3) |
| Oversized file | Refused before parsing (P2) |
| Local screen-lock limit looser than the official one | Refused (P4) |

## Traceability

| Requirement | Where |
|---|---|
| FR-POL-1 to FR-POL-3 | Policy loading; P1 to P6 |
| FR-SCOPE-2 | C1 |
| FR-CLS-1 to FR-CLS-4 | C2, C3, R0.3, C8 |
| FR-RULE-0a to FR-RULE-0e | R0.1 to R0.6; pure functions only |
| FR-RULE-1 to FR-RULE-8 | R1 to R7 |
| FR-CERT-1 to FR-CERT-4 | C4 to C9 |
| NFR-Q-1, NFR-Q-2 | Boundary tests per table; per-class tests |
| TST-PBT-1 to TST-PBT-5 | Testable properties above |
| SEC-REQ-9 | P1 |
