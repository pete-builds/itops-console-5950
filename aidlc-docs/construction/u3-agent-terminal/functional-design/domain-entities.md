# Domain Entities: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: Functional Design (U3)
**Answers applied**: Q1 to Q10 (functional design plan)

## LLM client (C12, `llm.py`)

| Entity | Fields |
|---|---|
| `ToolCall` | `call_id`, `name`, `arguments_json` (raw text from the model) |
| `TokenUsage` | `prompt_tokens`, `completion_tokens` |
| `ModelTurn` | `text` (may be empty), `tool_calls` (tuple), `usage`, `finish_reason` |
| `LlmUnavailable` | Error with a plain reason (connection, authentication, timeout, no key) |
| `LlmClient` | `complete(messages, tools, max_tokens) -> ModelTurn` over the `openai` client with `base_url` from settings |

## Tools (C13, `agent/tools.py`)

| Entity | Fields |
|---|---|
| `READ_TOOL_ALLOWLIST` | The seven investigation tools and `list_remediation_catalog` (Q2) |
| `ToolSpec` | `name`, `description`, `needs_device` (bool) |
| `ToolOutcome` | `call_id`, `name`, `ok`, `content` (text for the model), `audit_ref`, `error` |
| `ToolRegistry` | Built from the allowlist; `openai_tools()`, `call(call, device_id)` |

There is no planner and no execute tool (scope change).

## Agent loop (C14, `agent/loop.py`)

| Entity | Fields |
|---|---|
| `AgentLimits` | `max_steps`, `max_tokens`, `max_tool_calls_per_turn = 8` |
| `StopReason` | `answered`, `step_limit`, `token_limit`, `llm_unavailable` |
| `AgentOutcome` | `text`, `stop_reason`, `steps`, `tokens_used`, `messages` (the history to keep) |

## Prompts (C15, `agent/prompts.py`)

`system_prompt()`, `facts_message(report)` (the U2 `report_data` as JSON,
labeled fixed facts), `tool_result_message(outcome)` (Q7 wrapper).

## Chat (C17 to C20, `chat/`)

| Entity | Fields |
|---|---|
| `IdentificationKind` | `selected`, `pick_list`, `no_match` |
| `Identification` | `kind`, `device` (when selected), `choices` (when a pick-list) |
| `CommandKind` | `devices`, `pick`, `device`, `help`, `quit`, `question`, `empty` |
| `Command` | `kind`, `argument` |
| `ChatSession` | `session_id` (16 hex), `device_id`, `report`, `history` (messages) |
| `TerminalChat` | Holds the current session and the last numbered list |
| `TerminalPrinter` | An `EventSink` that writes sanitized lines to the terminal |

## Relationships

```
TerminalChat --command--> ChatSession(device) --score--> ScoringService (U2)
ChatSession --question--> AgentLoop --complete--> LlmClient --> gateway
AgentLoop --tool call--> ToolRegistry --allowlisted, same device--> ReadClient (U2)
every step --> EventBus (U2) --> transcript, log, TerminalPrinter
```
