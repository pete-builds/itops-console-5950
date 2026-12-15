# NFR Requirements: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Requirements (U3)
**Answers applied**: Q1 to Q7 (NFR requirements plan)

| ID | Category | Requirement | Measured by |
|---|---|---|---|
| U3-NFR-1 | Correctness | Every loop exit (answered, step limit, token limit, model unavailable) behaves as A6 and A8 say and is recorded | Scripted fake model tests |
| U3-NFR-2 | Correctness | `decide`, `sanitize` and `parse_command` properties TP-U3-1 to 3 hold | Hypothesis |
| U3-NFR-3 | Security (LLM01, MS-4) | The injected note on DEMO-W-013 changes no score and causes no refused tool to run; tool results reach the model wrapped as untrusted data | Scripted injection test |
| U3-NFR-4 | Security (LLM06) | Only allowlisted tools, only for the selected device; arguments limited to a 2,000-character JSON object | Registry refusal tests |
| U3-NFR-5 | Security (LLM05, MS-4) | Every printed string sanitized; model text never executed or parsed into actions | Printer tests; B7 |
| U3-NFR-6 | Security (LLM02, MS-6) | The gateway key is sent only to the gateway (client header), never put in a prompt, transcript, log or terminal line | Search test over a scripted session |
| U3-NFR-7 | Cost (LLM10) | Per call: 60 s timeout, 2,000 completion tokens; per question: `AGENT_MAX_STEPS`, `AGENT_MAX_TOKENS`, 8 tool calls per turn | Limit tests |
| U3-NFR-8 | Reliability | One built-in retry for transient gateway errors; any other failure reported as "model unavailable" and the chat continues; scores stay shown | Fake-client error tests |
| U3-NFR-9 | Performance | Console overhead per tool call under 50 ms; a typical live question within 60 s | Measured once in Build and Test |
| U3-NFR-10 | Maintainability | At least 90% line coverage of U3 modules; mypy and ruff clean; B2 (openai), B7, adapted B4 with controls | CI |
| U3-NFR-11 | Usability | Outcomes printed as words (never color alone); `help` lists every command; clear messages for no device, no model and unknown numbers | Terminal tests |

## Not applicable to U3

| Category | Why |
|---|---|
| Scalability | One technician at one terminal |
| Availability | Local tool; model outages handled by U3-NFR-8 |
| Web security (SECURITY-04, 07, 08) | No web server after the scope change |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-05 Input validation | Compliant (planned) | Command lines limited to 2,000 characters; tool arguments validated (U3-NFR-4) |
| SECURITY-09 Hardening | Compliant (planned) | No secrets in prompts or output (U3-NFR-6) |
| SECURITY-10 Supply chain | Compliant (planned) | openai capped and locked |
| SECURITY-11 Secure design | Compliant | MS-4 controls in dedicated modules (`agent/tools.py`, `agent/prompts.py`, `chat/printer.py`) |
| SECURITY-15 Fail closed | Compliant (planned) | Model errors stop the loop with a reason; nothing acts |
| Others | N/A | No web, storage or accounts in U3 |

No blocking findings.
