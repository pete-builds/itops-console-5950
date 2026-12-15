# Logical Components: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Design (U1)

U1 has no infrastructure components (no queue, cache, store or network
service). Its logical components are modules, test support and the CI
pipeline.

| Component | Location | Responsibility | NFRs |
|---|---|---|---|
| Core types | `itops_console/baseline/models.py` | Enums and frozen dataclasses from `domain-entities.md` | TP-8 |
| Policy loader | `itops_console/baseline/policy.py` | `parse_policy`, `dump_policy`, `PolicyError`; the only input boundary in U1 | U1-NFR-6, U1-NFR-7 |
| Rule functions and table | `itops_console/baseline/rules.py` | `is_fresh`, seven `evaluate_*` functions, `apply_unreliable_source`, `RULES` table | U1-NFR-1, U1-NFR-2 |
| Certification | `itops_console/baseline/certification.py` | `resolve_device_class`, `device_status`, `is_stopped_reporting`, `score_device` | FR-CERT-*, TP-2, TP-4, TP-9 |
| Example policy | `policy/baseline.example.yaml` | The values in `business-rules.md`; loaded by tests and by U2 at startup | US-5.4 |
| Domain strategies | `tests/support/strategies.py` | Hypothesis generators for evidence, policies and devices | PBT-07 |
| Hypothesis profiles | `tests/conftest.py` | `ci` and `dev` profiles | PBT-08 |
| Architecture checker | `tests/architecture/` | B1 and B9 with control tests | U1-NFR-4, U1-NFR-7 |
| CI pipeline | `.github/workflows/ci.yml` | The gates in NFR Q6, Actions pinned to SHAs | U1-NFR-8, U1-NFR-9 |

## Interfaces offered to later units

| Consumer | Uses |
|---|---|
| U2 scoring service | `parse_policy`, `score_device`, the evidence types (target of the evidence adapter) |
| U3 prompts | `DeviceReport`, `CheckResult` (rendered as fixed facts for the model) |

## Text alternative for the dependency direction
`certification.py` calls `rules.py`; both use `models.py`; `policy.py` uses
`models.py`. Nothing in `baseline/` imports anything outside it except the
standard library, pydantic and pyyaml. Later units import `baseline/`; it
never imports them.
