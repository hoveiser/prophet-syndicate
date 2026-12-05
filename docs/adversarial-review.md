# Adversarial Review: ProphetSyndicate Milestone v2 Ecosystem Capital Router

Date: 2026-12-05
Contract: `contracts/prophet_syndicate.py` (runner `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`, 37,425 bytes LF normalized)
Deployed: `0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599` (GenLayer Studionet, Chain ID 61999)
Baseline Comparison: Base v2 (commit `36beecc32864e53e2c634582be8fa9e3da3ac561`, contract `0x0F9e290348e1500fA0800DDB89e5d770723038ef`)
Linked Ecosystem Contracts:
- `ProphetSentinel` (remediated v2): `0x3a4Ba933601c6DAd4B69ad5Ca6a18e19e0cfC468`
- `ProphetGrid` (v1): `0x31C53838fF49168128D772625e34d3D2F7e11116`

## Executive Summary: 0 OPEN Findings

Milestone v2 resolves every Steward defect raised against Milestone v1 and hardens all 12 Steward Rules relative to the last rewarded release (`36beecc32864e53e2c634582be8fa9e3da3ac561`).

---

## Safeguard Matrix vs Last Rewarded Version (`36beecc32864e53e2c634582be8fa9e3da3ac561`)

| Security Dimension | Base v2 (`36beecc`) Behavior | Milestone v1 Defect | Milestone v2 Remediated Guarantee | Status |
|---|---|---|---|---|
| Sentinel Routing Integration | No `ProphetSentinel` integration; routing driven solely by VIX/depth feeds and manual `deploy_routed_capital_to_prophet_grid` split inputs | Synced Sentinel round stored metadata without affecting direction, band, or sizing | `sync_sentinel_signal` fails closed if unaudited, zero verified forecasters, or wrong `market_id`. `execute_epoch_routing` reverts if unsynced and calls `_compute_routing_plan` deterministically to pick `"YES"`, `"NO"`, or `"NONE"` (`SENTINEL_DEFENSIVE_HOLD`) and quantized 250-bps sizing | RESOLVED |
| Grid Return Verification | Estimated `preview_payout` / `principal` used blindly inside `reconcile_prophet_grid_position` without awaiting settlement claim delta | Copied `deployed_amount` as `reconciled_pgt` regardless of outcome | Two-step fail-closed lifecycle: `initiate_grid_claim` verifies resolved/refundable `ProphetGrid` state and snapshots pre-claim PGT balance; `reconcile_grid_settlement` verifies cleared shares and actual observed PGT balance delta (0 PGT on losing trades), idempotently protected by `reconciled_epoch_keys` | RESOLVED |
| Holder-Bound PGT Withdrawals | No shared PGT withdraw endpoint (`reconciled_proceeds_total` stayed internal) | Added `withdraw_reconciled_pgt(recipient, amount)` against a global pool accessible by any caller | Removed shared withdraw method completely. Added per-address `epoch_holder_senior`, `epoch_holder_junior`, `epoch_holder_settled`, and `entitled_pgt_balances`; `claim_epoch_entitlement` credits only caller's exact Senior-first waterfall share; `withdraw_entitled_pgt` strictly checks `0 < amount <= entitled_pgt_balances[sender]` | RESOLVED |
| Partial Principal Preservation | `_release_principal` wiped entire tranche balance into `refundable_balances` upon settlement/withdrawal | Added `withdraw_lp_principal` calling `_release_principal` which zeroed out the holder's remaining principal on any partial amount | Added idle maps `senior_principal` and `junior_principal` plus `withdraw_principal_pgt(tranche, amount)` deducting strictly `amount` so remaining balance equals `bal - amount` across arbitrary partial sequences (`1000 -> 700 -> 300 -> 0`), matching `withdraw_entitled_pgt` and `withdraw_refund` | RESOLVED |

---

## Detailed Adversarial Verification Notes

### 1. Asset-Domain Separation & Conservation (Rules 3, 8, 10)
- **Domain A (PGT)**: `senior_principal`, `junior_principal`, `epoch_holder_senior`, `epoch_holder_junior`, `entitled_pgt_balances`, `cumulative_pgt_reconciled`, and `cumulative_pgt_withdrawn` track prediction-market collateral backed 1:1 on `ProphetGrid`. Locked epoch principal cannot be withdrawn through `withdraw_principal_pgt`.
- **Domain B (Native GEN)**: `native_custody_balance == refundable_total + bond_total + syndicate_yield_pool_wei` is enforced at all times with 0 wei stranded residue. All bonds and fees are explicitly routed upon epoch settlement (`reconcile_grid_settlement`), zero-utilization (`STATUS_ZERO_UTIL`), or timeout recovery (`claim_epoch_principal_refund`).
- **Real EOA Dispatch**: `withdraw_refund` invokes `@gl.evm.contract_interface IEoaRecipient.emit_transfer(value=w)` and preserves `refundable_balances[acc]` intact if native delivery fails.
- **Finding Status**: RESOLVED / TESTED (0 OPEN findings).

### 2. Dual-Source Consensus & Determinism (Rules 4, 6, 9)
- Both `macro_feed_url` and `market_depth_url` must return `>= 32` sanitized characters via `gl.nondet.web.render`, otherwise the contract fails closed with `[EXTERNAL] EVIDENCE_UNAVAILABLE_FAIL_CLOSED`.
- Volatility, tail risk, and Sentinel-derived allocation percentages are snapped to a discrete 250-bps grid inside consensus (`gl.eq_principle.prompt_comparative`) and re-derived deterministically before mutating storage.
- **Finding Status**: RESOLVED / TESTED (0 OPEN findings).

### 3. Verification Matrix
| Check | Scope | Result | Status |
|---|---|---|---|
| Contract Size | Strict `< 37,500` bytes LF normalized | 37,425 bytes | PASS |
| Static Analysis | `genvm-lint check contracts/prophet_syndicate.py` | 0 errors (21 methods: 5 view, 16 write) | PASS |
| Direct Mode Suite | `python -m pytest tests/ -q` (`genlayer-test==0.29.2`) | 96 tests passed (100%) | PASS |
| Frontend ABI Parity | `scripts/verify_frontend_abi_parity.py` | 0 mismatches (20 calls verified) | PASS |
| Studionet Live Run | Chain 61999 (`ProphetSentinel` v2 + `ProphetSyndicate` v2 + `ProphetGrid` v1) | Finalized `SUCCESS` lifecycle | PASS |
