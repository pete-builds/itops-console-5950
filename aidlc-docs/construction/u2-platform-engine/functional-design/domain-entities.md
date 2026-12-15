# Domain Entities: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Functional Design (U2)
**Answers applied**: Q1 to Q11 (functional design plan)

## Settings (C26, `settings.py`)

| Field | Variable | Default | Rule |
|---|---|---|---|
| `llm_base_url` | `LLM_BASE_URL` | none | `https://` only; required when a key is set |
| `llm_api_key` | `LLM_API_KEY` | none (scoring-only mode, Q2) | Secret; never logged or shown |
| `llm_model` | `LLM_MODEL` | `claude-opus-5-5` | 1 to 100 characters |
| `llm_timeout_secs` | `LLM_TIMEOUT_SECS` | `60` | 1 to 600 |
| `agent_max_steps` | `AGENT_MAX_STEPS` | `15` | 1 to 50 |
| `agent_max_tokens` | `AGENT_MAX_TOKENS` | `60000` | 1,000 to 500,000 |
| `baseline_policy_path` | `BASELINE_POLICY_PATH` | `policy/baseline.example.yaml` | Must exist |
| `transcript_dir` | `TRANSCRIPT_DIR` | `transcripts` | Created 0700 if missing |
| `log_dir` | `LOG_DIR` | `logs` | Created 0700 if missing |

Derived: `model_enabled = llm_api_key is not None`. Dropped by the scope
change: `LLM_EVAL_MODEL`, `ITOPS_READ_URL`, `ITOPS_ACT_URL`,
`ITOPS_READ_TOKEN`, `ITOPS_ACT_TOKEN`, `APPROVAL_TIMEOUT_SECS`, `WEB_PORT`.

`SettingsError.problems`: one line per bad variable, naming the variable and
the rule, never its value.

## Events (C27, `events.py`)

| Entity | Fields |
|---|---|
| `EventKind` | `session_started`, `session_ended`, `notice`, `device_list`, `device_pick_list`, `device_selected`, `device_no_match`, `scoring_started`, `scoring_result`, `model_turn`, `tool_call`, `tool_result`, `agent_stopped`, `llm_unavailable`, `engine_error`, `error` (read-path kinds only; approval kinds dropped) |
| `Severity` | `info`, `warning`, `error` |
| `SessionEvent` | `kind`, `at` (UTC), `session_id` (or `None`), `severity`, `data` (JSON values only, secrets already redacted) |
| `EventSink` | Protocol with `handle(event)` |
| `EventBus` | Holds sinks in fixed order (transcript, log, terminal), the clock and the secret values to redact |

## Transcript (C28, `transcript.py`)

| Entity | Fields |
|---|---|
| `TranscriptRecord` | `seq` (1 upward per session), `at`, `session_id`, `kind`, `severity`, `data` |
| `TranscriptWriter` | An `EventSink`; one append-only file per session (Q9) |

The transcript viewer page and `TranscriptReader` were dropped with U4.

## Engine contract (C6 read client, C8 evidence adapter)

| Entity | Fields |
|---|---|
| `DeviceSummary` | `device_id`, `hostname`, `serial`, `assigned_person`, `os`, `tdx_status` |
| `DeviceCandidate` | the same plus `matched_on` (`device_id`, `hostname`, `serial`, `assigned_person`) |
| `CatalogEntry` | `remediation_id`, `name`, `fixes_check`, `remote` (bool), `summary` |
| `ToolResult` | `tool`, `content` (JSON object), `audit_ref` |
| `EngineEvidence` | Boundary model mirroring `DeviceEvidence` with ISO 8601 timestamps that must carry a UTC offset; `extra="forbid"` |
| `EngineError` | Base error; subclasses `EngineUnavailable`, `EngineRefusal` (`text` verbatim), `EvidenceShapeError` |

## Demo engine (new, `demo_engine/`)

| Entity | Fields |
|---|---|
| `FixtureDevice` | `device_id`, `hostname`, `serial`, `assigned_person`, `os`, `os_version`, `k2_class`, `tdx_class`, `tdx_status`, `teaching_point`, evidence written with ages in days, `notes` (free text, used by the MS-4 device) |
| `DemoFleet` | The 22 fixture devices, materialized against a start time (Q5) |
| `AuditEntry` | `audit_ref`, `tool`, `arguments`, `at` |
| `DemoEngine` | The fastmcp server, the fleet and the audit list |

## Scoring service (C11, `scoring.py`)

`ScoringService(read, policy, clock, events)`: `score_device(device_id,
session_id) -> DeviceReport`. `score_fleet` and the catalog source were
dropped with U5; the catalog is read by U3's agent through a read tool.
