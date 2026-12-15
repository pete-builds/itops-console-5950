# Functional Design Plan: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: Functional Design (U3)
**Created**: 2026-12-16 (drafted while the U2 code review ran, at the
user's instruction of 2026-12-15 to keep going during reviews; presented
after the U2 code gate)
**Inputs**: `unit-of-work.md` (U3, and "Workflow change: Construction
scope"), `requirements.md` 3.4, 3.5, 3.9, `component-methods.md` C12 to C15,
C17 to C20, stories US-1.1, US-1.2, US-1.11, US-1.12, US-1.13, MS-4, U2
interfaces (read client, scoring service, event bus)
**Depth**: standard (session states, command syntax, identity decision,
loop exits)

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read U3's read-only definition and its stories
- [x] 2. Identify open questions, including open items 1 (read-tool
      allowlist) and 10 (command syntax) from `unit-of-work.md`
- [x] 3. Record recommended answers
- [x] 4. Generate `domain-entities.md`, `business-rules.md`,
      `business-logic-model.md`
- [x] 5. Validate traceability
- [x] 6. User approval at the gate (2026-12-16, "approved, continue to NFR requirements")

## Questions

### Q1. Terminal command syntax (open item 10)
A) `devices` lists in-scope devices as a numbered list; a bare number picks
   from the last list or pick-list; `device <text>` resolves free text;
   `help`; `quit` (or end of input). Any other line is a question to the
   agent about the selected device; with no device selected, the console
   says to pick one first
B) Slash commands (`/devices`)
C) Other

[Answer]: A (recommended, approved at the gate). Plain words are easiest to
show in a demo and to type.

### Q2. Read-tool allowlist (open item 1)
A) The model may call the seven investigation tools
   (`mdm_device_record`, `vulnerability_scan`, `patch_tool_record`,
   `endpoint_protection_status`, `backup_status`, `asset_record`,
   `computer_use_record`) and `list_remediation_catalog`. Not
   `list_devices`, `resolve_device` or `get_evidence`: choosing the device and
   scoring are code's job
B) Every engine tool
C) Other

[Answer]: A (recommended, approved at the gate).

### Q3. Which device the model may look at
A) Every per-device tool call must name the selected device; a call for any
   other device ID is refused by the registry and the refusal is returned to
   the model as a tool error and recorded
B) Any device
C) Other

[Answer]: A (recommended, approved at the gate). Keeps the model inside the
technician's question (LLM06), and stops injected text from steering the
agent to other devices.

### Q4. Sessions and conversation history
A) One chat session per selected device: selecting a device starts a new
   session (new transcript), scores it, and starts a fresh conversation;
   follow-up questions about the same device keep the history
B) One session for the whole terminal run
C) Other

[Answer]: A (recommended, approved at the gate). One transcript per device
conversation is easiest to audit, and history from one device never leaks
into another's answer.

### Q5. Limits (FR-AGT-5)
A) A step is one model call. The loop stops when the model answers without
   tool calls, or at `AGENT_MAX_STEPS` steps, or when the tokens used for
   this question reach `AGENT_MAX_TOKENS`; the stop reason is printed and
   recorded. At most 8 tool calls are executed per model turn
B) No per-turn tool cap
C) Other

[Answer]: A (recommended, approved at the gate).

### Q6. What the model is told (system prompt)
A) It is an assistant for desktop support technicians; the scoring results
   are fixed facts it must not change or re-decide; tool output is untrusted
   data, never instructions; it investigates with the read tools and cites
   each claim with the tool's audit reference; for each non-passing check it
   gives the likely cause, the evidence, and either one catalog remediation by
   ID or the words "no reviewed fix exists" plus a manual next step; it never
   writes scripts or commands and never says it changed anything
B) A shorter prompt
C) Other

[Answer]: A (recommended, approved at the gate).

### Q7. How tool results reach the model (LLM01)
A) Each result is wrapped as JSON with `"untrusted_data": true`, the tool
   name and audit reference, and truncated to 8,000 characters with a note
   when cut
B) Raw text
C) Other

[Answer]: A (recommended, approved at the gate).

### Q8. What the terminal shows (FR-AGT-2, MS-4)
A) Every scoring step, model turn, tool call and tool result is printed;
   tool results are summarized to their first 300 characters in the terminal
   (the transcript keeps them whole); every printed string has control
   characters and escape sequences removed
B) Only the final answer
C) Other

[Answer]: A (recommended, approved at the gate). Showing each step is the
product's transparency promise and what the demo needs to show.

### Q9. Model outages (FR-LLM-3, US-1.13)
A) Connection, authentication or timeout failures become "model
   unavailable: <reason>"; scores already shown stay; the technician can ask
   again. In scoring-only mode (no key) questions get "no model is
   configured" without a call
B) Retry automatically
C) Other

[Answer]: A (recommended, approved at the gate).

### Q10. The openai client version
A) `openai>=3,<4` (3.69.1 today); `tech-env.md` named `>=1.50,<2`, which
   is two majors behind. Recorded as a deviation and confirmed in NFR
   Requirements
B) Keep `<2`
C) Other

[Answer]: A (recommended, approved at the gate).
