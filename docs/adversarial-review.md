# Adversarial Review: ProphetSyndicate Milestone v1 (GenVM v0.4)

Date: 2026-12-20
Contract: `contracts/prophet_syndicate.py` (runner `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`)
Deployed: `0x7944C0168f98F2ebe8729666072b919310b94Cd7` (GenLayer Studionet, Chain ID 61999, open Epoch 1 live with 7-day subscription window)
Baseline Comparison: Previous release `4f2bf03` (`0xf0F92FEC3D4f32EFa5CF1e907A693390E5D5bf5a`, full Epoch 2 settlement lifecycle)
Linked Ecosystem Contracts:
- `ProphetSentinel`: `0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17`
- `ProphetGrid`: `0x31C53838fF49168128D772625e34d3D2F7e11116`

## Executive Summary: 0 OPEN Findings

This release remediates all three Steward rejection defects for `ProphetSyndicate`, migrates frontend fee handling to `genlayer-js@2.2.1`, and adds a login-free public on-chain telemetry view.

---

## 1. State Machine Table

| Status | Allowed Callers | Write Method | Next Status | Fund Effect |
|---|---|---|---|---|
| (none) | Any | `propose_routing_epoch_payable` | `SUBSCRIPTION_OPEN` | Locks `routing_bond_wei` in `bond_custody`; surplus to `refundable_balances` |
| `SUBSCRIPTION_OPEN` (before close) | Any | `subscribe_senior_tranche_payable` / `subscribe_junior_tranche_payable` | `SUBSCRIPTION_OPEN` | 25 bps fee to `syndicate_yield_pool_wei`; net PGT minted on `ProphetGrid` |
| `SUBSCRIPTION_OPEN` (before close) | Holder | `commit_idle_principal_to_epoch` | `SUBSCRIPTION_OPEN` | Moves caller's idle PGT into epoch lock |
| `SUBSCRIPTION_OPEN` / `CHALLENGED` | Any | `sync_sentinel_signal` | unchanged | Reads live `ProphetSentinel.get_round`; stores auth, prob, brier, timestamp |
| `AWAITING_CONSENSUS_AUDIT` | Any | `execute_epoch_routing` | `FINALIZED` or `REFUNDABLE_ZERO_UTILIZATION` | Re-verifies Sentinel freshness & status; runs dual-source consensus; buys `ProphetGrid` shares on YES/NO |
| `CHALLENGE_WINDOW_OPEN` | Any | `challenge_routing_allocation_payable` | `CHALLENGED` | Locks 2x bond into `syndicate_yield_pool_wei` (max 2 challenges) |
| `FINALIZED` (market terminal) | Any | `initiate_grid_claim` | `FINALIZED` | Snapshots `pre_claim_grid_pgt_balance` and `expected_payout_cap`; emits Grid claim/refund |
| `FINALIZED` (claim initiated) | Any | `reconcile_grid_settlement` | `SETTLED` | Verifies cleared shares & capped observed PGT delta; runs Senior-first waterfall |
| `SETTLED` / `REFUNDABLE_ZERO_UTILIZATION` | Entitled holder | `claim_epoch_entitlement` | unchanged / `PRINCIPAL_RELEASED` | Credits caller's exact waterfall share to `entitled_pgt_balances[sender]` |
| `PRINCIPAL_REFUND_OPEN` (no deployed pos) | Locked holder | `claim_epoch_principal_refund` | `PRINCIPAL_REFUND_CLAIMABLE` / `PRINCIPAL_RELEASED` | Moves 100% of caller's locked PGT back to idle principal |
| Any | Holder | `withdraw_entitled_pgt` / `withdraw_principal_pgt` | unchanged | Deducts `amount` from caller's own ledger and emits `transfer_tokens` |
| Any | Holder | `withdraw_refund` / `claim_refundable_balance` | unchanged | Dispatches native GEN via `IEoaRecipient.emit_transfer`; preserves credit on failure |

---

## 2. Remediated Steward Defects

| Defect | Root Cause Fix | Proving Tests | Status |
|---|---|---|---|
| Defect #1: `ProphetSentinel` signals must drive capital routing | `_compute_routing_plan` uses `sentinel_auth_bps`, `sentinel_calibrated_prob_bps`, and `sentinel_brier_bps` (`eff_conf = min(auth, brier)`) to select side (`YES`/`NO`/`NONE`), compute distinct `senior_allocation_bps` (capped at half band cap, weighted by `eff_conf`) and `junior_allocation_bps`, and halt if `eff_conf < 5000` or stale (`max(1800, to_win // 2)`). `execute_epoch_routing` re-reads `ProphetSentinel.get_round` live and writes the full Sentinel snapshot and tranche split into `GridPositionRecord`. | `test_26`-`test_33`, `test_97`, `test_98`, `test_99` | FIXED |
| Defect #2: Reconciliation must verify real `ProphetGrid` returns | Tracks monotonic `expected_grid_pgt_balance` and snapshots `expected_payout_cap` from `ProphetGrid.preview_payout` / `get_market`. `reconcile_grid_settlement` fails closed if market is unresolved, shares remain uncleared, or delta is 0 on non-loss; caps observed delta by `expected_payout_cap` and forces `0` on `LOSS` so unsolicited PGT dust cannot spoof returns. | `test_95`, `test_100`, `test_101` | FIXED |
| Defect #3: Strict entitled-holder-only withdrawals & custody isolation | Every withdrawal, claim, and refund binds strictly to `gl.message.sender_address` with no admin override or global pool withdraw endpoint. Domain A (PGT) and Domain B (native GEN) maintain exact 0-wei conservation (`claimable_wei + locked_bond_wei + yield_pool_wei == native_custody_balance`). | `test_88`-`test_91`, `test_102` + live studionet `epoch2:claim_bob` rejection | FIXED |

---

## 3. Consensus, Liveness & Input Validation Notes

- All deadlines derive deterministically from `gl.message_raw["datetime"]` with strict floor/ceiling bounds on constructor windows (`MIN_SUB_W=60`, `MIN_CH_W=60`, `MIN_TO_W=120`, `MAX_W=2592000`).
- Dual-source external reads (`macro_feed_url`, `market_depth_url`) sanitize output (`<>{}` stripped for text, `<` `>` control chars and `</` defused for JSON strings, max 6000 chars) and fail closed with `[EXTERNAL] EVIDENCE_UNAVAILABLE_FAIL_CLOSED` if fewer than 32 chars.
- Quantized volatility/tail metrics and derived routing splits are checked for exact match against `_compute_routing_plan` after `gl.eq_principle.prompt_comparative`.
- Direct-mode tests exercise only the leader path; live `studionet` execution provides validator consensus proof.
- **Strict Missing/Null Field Audit (`DePINCoverageVerifier` pattern):** Added `_jnum_strict` and `_req_int` across `_read_sentinel_round` (`status`, `market_id`, `agents`, `fabricated`, `source_bps`, `quantized_source_authenticity_bps`, `ensemble_probability_bps`, `quantized_brier_accuracy_bps`), `execute_epoch_routing` (fixing silent clamp of missing/invalid `quantized_vol_bps`/`quantized_tail_risk_bps` before `_compute_routing_plan`), `initiate_grid_claim`, and `reconcile_grid_settlement`. Verified by `test_103`-`test_108`.
- **Frontend View-Key Parity & `BigInt` Guards (`ArenaVeritas` pattern):** Added `safeWholeGen` and hardened `wei`/`readScalar`. Replaced unguarded `BigInt(...)` on raw form state in `AuditConsole.tsx` and `VolatilityStressMatrix.tsx`. Extended `scripts/verify_frontend_abi_parity.py` to check 95 view-response key accesses (`summary`, `holder`, `epoch`, `position`, `telemetry`) with `0` mismatches.
- **GenVM v0.4 Runner Header Check (`kzybg95...`):** Probed `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` on `studionet` (`v0.4.0-rc1-x86_64-linux-release`). It failed schema loading with `NameError: name 'gl' is not defined` (under `from genlayer import *`) and `ModuleNotFoundError: No module named 'genlayer.gl'` (under `import genlayer.gl as gl`). Kept `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`, matching live `ProphetSentinel` and `ProphetGrid`.

---

## 4. Verification Matrix

| Check | Command / Scope | Result | Status |
|---|---|---|---|
| StudioNet Schema | `gen_getContractSchemaForCode` on `studio.genlayer.com/api` | OK (21 methods) | PASS |
| Static Analysis | `genvm-lint lint contracts/prophet_syndicate.py` | 3 checks passed (note: local `genvm-lint` cache lacks `1jb45aa8` tarball) | PASS |
| Direct Mode Suite | `pytest -q` (`genlayer-test==0.29.2`, `genlayer-py==0.16.3`) | 108 passed | PASS |
| Frontend Build | `npm run build --prefix frontend` (`genlayer-js@2.2.1`) | `tsc --noEmit && vite build` clean | PASS |
| ABI + View-Key Parity | `python scripts/verify_frontend_abi_parity.py` | 0 mismatches (20 calls, 95 view keys, BigInt guard) | PASS |
| Studionet Live Run (R2) | Chain 61999 (`0x7944C0168f98F2ebe8729666072b919310b94Cd7`) | 9/9 `FINALIZED`, `ok=True`, Epoch 1 OPEN (`COLLECTING_SUBSCRIPTIONS`, `sentinel_synced=True`) | PASS |
| Studionet Full Settlement | Chain 61999 (`0xf0F92FEC3D4f32EFa5CF1e907A693390E5D5bf5a`) | 48 txs, Epoch 2 win settlement, `native_custody=0` | PASS |
