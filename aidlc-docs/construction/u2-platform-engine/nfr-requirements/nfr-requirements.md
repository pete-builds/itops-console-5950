# NFR Requirements: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Requirements (U2)
**Answers applied**: Q1 to Q7 (NFR requirements plan)

| ID | Category | Requirement | Measured by |
|---|---|---|---|
| U2-NFR-1 | Correctness | Every fixture device scores to the expected status in `business-logic-model.md` section 3 | One test over the whole fleet |
| U2-NFR-2 | Correctness | Transcript round trip (TP-U2-1) and redaction (TP-U2-2) hold under Hypothesis; fixture ages are independent of the start time (TP-U2-3) | Property tests |
| U2-NFR-3 | Reliability (SECURITY-15) | Settings, policy and engine failures stop startup with a reason; per-device engine errors are reported and the session continues; a failing sink does not stop the others | Tests per failure |
| U2-NFR-4 | Security (SECURITY-03, 09; MS-6) | No secret value in any transcript, log line or error message; settings errors name variables, never values | Redaction property and an end-to-end search test |
| U2-NFR-5 | Security (SECURITY-05) | Evidence from the engine validated with `extra="forbid"`, UTC-offset timestamps, known enum values; free text limited to 100 characters | Adapter refusal tests |
| U2-NFR-6 | Security (SECURITY-13 adapted) | Transcript and log directories 0700, files 0600; transcripts append-only | Permission test; B8 |
| U2-NFR-7 | Performance | Startup under 3 s; one device scored under 200 ms | Measured once in Build and Test (Q3) |
| U2-NFR-8 | Maintainability | At least 90% line coverage of U2 modules; mypy and ruff clean; B2, B6, B8 enforced with controls | CI |
| U2-NFR-9 | Usability (terminal) | Library log lines never reach the terminal (Q7) | Test that a tool error prints nothing to stdout or stderr |
| U2-NFR-10 | Supply chain (SECURITY-10) | New dependencies capped and locked with hashes; pip-audit clean | CI |

## Not applicable to U2

| Category | Why |
|---|---|
| Scalability | One technician, 22 fixture devices, one process |
| Availability | Local tool, no service level; the engine is in-process |
| Web security (SECURITY-04, 07, 08) | No web server after the scope change |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-03 Logging | Compliant (planned) | U2-NFR-4, JSON logs with session ID |
| SECURITY-05 Input validation | Compliant (planned) | U2-NFR-5 |
| SECURITY-09 Hardening | Compliant (planned) | No secrets or stack traces in output |
| SECURITY-10 Supply chain | Compliant (planned) | U2-NFR-10 |
| SECURITY-13 Integrity | Compliant (planned) | U2-NFR-6 |
| SECURITY-14 Alerting | Compliant (planned, adapted) | Engine errors logged at WARNING and shown once in the terminal |
| SECURITY-15 Fail closed | Compliant (planned) | U2-NFR-3 |
| SECURITY-01, 02, 04, 06, 07, 08, 11, 12 | N/A | No web server, accounts, network service or storage beyond local files |

No blocking findings.
