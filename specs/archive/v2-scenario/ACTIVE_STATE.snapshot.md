# Historical Goal State Snapshot: v2-scenario-goal

- **historical_snapshot**: `true`
- **authority**: `none (read-only archive snapshot; do not recover runtime authority from this file)`
- **feature**: `v2-scenario`
- **goal_id**: `v2-scenario-goal`
- **goal_status**: `stopped`
- **generated_at**: `2026-12-25T11:08:11+08:00`
- **runtime_source**: `.loopx/goals/v2-scenario-goal/ACTIVE_GOAL_STATE.md`

## State Summary

---
status: active
owner_mode: goal
objective: "V2: 识别三级业务场景（规格与合成验收用例；Gate 1 前不开发业务代码）"
updated_at: 2026-12-24T17:58:21+08:00
adapter_id: v2-scenario-goal
handoff_mode: hard_lease
---

# Active Goal State

## Objective

> V2: 识别三级业务场景（规格与合成验收用例；Gate 1 前不开发业务代码）

## Authority Sources

- No explicit goal document was provided during bootstrap.

## Operating Contract

- Treat this file as the durable goal state for future agent ticks.
- Treat the authority sources above as the first context to inspect before acting.
- Read current project evidence before choosing the next action.
- Run a bounded progress segment when useful; it does not have to be one tiny step.
- Keep private evidence, credentials, local paths, and raw logs out of public commits.
- End each tick with changed files, validation, residual risk, and the next action.

## Execution Profile

- `cadence=bounded_progress_segment minimum=multi_surface_or_implementation include=coherent_artifact,targeted_validation,state_writeback spend_rule=spend_only_after_artifact_validation_writeback small_streak_threshold=2`
- Repeated small-scale follow-through should expand the next delivery batch or report a blocker before spending quota.

## Non-Goals

- Do not perform irreversible production operations without explicit approval.
- Do not publish private project evidence.
- Do not optimize for activity if no useful artifact or decision can be produced.

## User Todo / Owner Review Reading Queue
