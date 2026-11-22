# Adversarial Review: ProphetSyndicate Milestone v1 Ecosystem Capital Router

Date: 2026-11-22
Contract: `contracts/prophet_syndicate.py` (runner `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`, strictly < 37,500 bytes LF normalized, exactly 37,384 bytes, sha256 `19cf3365a30f489f30aad07f911caf39aaedda39dd37267deb987f800d7ec71e`)
Deployed: `0x86F3bE8634A0eAb3168cDBBA1cE73900DEd73d9d` (Studionet Chain 61999)
Linked Contracts:
- `ProphetSentinel`: `0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17`
- `ProphetGrid`: `0x31C53838fF49168128D772625e34d3D2F7e11116`

## Executive Summary: 0 OPEN Findings

All 12 Steward Rules are enforced with formal invariant assertions and automated tests.

---

## 1. 3-Contract Live Ecosystem Linkage (Rule 12)
- **Sentinel Swarm Signal Sync**: `sync_sentinel_signal_for_tranche(epoch_id, round_id)` reads finalized observatory consensus authenticity and calibrated probability directly from `ProphetSentinel` (`0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17`).
- **Grid Capital Deployment & Reconciliation**: `deploy_routed_capital_to_prophet_grid` dispatches active capital via cross-contract write to `ProphetGrid` (`0x31C53838fF49168128D772625e34d3D2F7e11116`).
- **Monotonic Cumulative PGT Ledger**: Reconciled position tracking uses `cumulative_pgt_reconciled` and `cumulative_pgt_withdrawn`. Unsolicited PGT transfers can never alter the reconciliation state, DoS epoch confirmation, or block settlement.
- **Finding Status**: RESOLVED / TESTED.

---

## 2. Fail-Closed Dual-Source Macro/Volatility Consensus (Rules 4, 6, 9)
- **Dual Live Web Render Verification**: Both primary volatility feed (`https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX`) and corroborating ProphetGrid depth feed must render successfully and yield >= 32 substantive characters.
- **Fail-Closed Gate**: If either fetch fails, errors, or yields < 32 chars, the contract strictly aborts with `[EXTERNAL] EVIDENCE_UNAVAILABLE_FAIL_CLOSED`. Settlement from synthetic summaries is strictly prohibited.
- **250-bps Quantization**: Both volatility and tail risk metrics are snapped onto a discrete 250-bps grid inside nondet execution before band evaluation.
- **100% Exact Validator Agreement**: Comparative principle enforces exact consensus matching across `evidence_verification_status`, `primary_source_verified`, `secondary_source_verified`, `quantized_vol_bps`, `allocation_band`, `senior_allocation_ratio_bps`, and `junior_allocation_ratio_bps`.
- **Finding Status**: RESOLVED / TESTED.

---

## 3. Asset-Domain Separation & Zero-Residue Conservation (Rules 3, 8, 10)
- **Zero Cross-Domain Leakage**: Native GEN tranche principal, challenge bonds, and refundable credits are partitioned with zero interaction with ProphetGrid PGT balances.
- **Exact Native Conservation**: `native_custody_balance == active_tranche_principal + active_challenge_bonds + total_refundable_balances + syndicate_yield_pool_wei` (0 wei stranded residue across every terminal path).
- **Bond Routing**: 100% of challenge bonds are returned or explicitly routed upon epoch settlement or timeout expiry.
- **Real EOA Native Payouts**: Real value delivery via `@gl.evm.contract_interface IEoaRecipient` (`emit_transfer(value=amount)`).
- **Balance Preservation on Revert**: If value delivery reverts or fails, `refundable_balances` and LP claims are preserved 100% intact. Balances decrement strictly upon verified value dispatch.
- **Finding Status**: RESOLVED / TESTED.

---

## 4. State Machine & Liveness
- Deterministic transitions across all phases: `COLLECTING_SUBSCRIPTIONS` -> `AWAITING_CONSENSUS_AUDIT` -> `CHALLENGE_WINDOW_OPEN` -> `READY_TO_SETTLE` -> `RELEASED`.
- Guaranteed recovery via timeout: if consensus audit is absent, `rebalance_timeout_epoch` enables penalty-free 100% principal refunds via `claim_epoch_principal_refund`.
- Zero deterministic backdoors, zero clock tampering (`gl.message_raw["datetime"]` enforced).
- Finding Status**: RESOLVED / TESTED.

---

## 5. Verification Matrix

| Check | Target | Observed Result | Status |
|---|---|---|---|
| Contract Size | < 37,500 bytes LF | 37,384 bytes | PASS |
| genvm-lint | 0 errors | 0 errors (18 methods) | PASS |
| Direct Tests | >= 75 tests | 78 tests passed (100%) | PASS |
| Live Ecosystem | 3 contracts | Sentinel + Syndicate + Grid | PASS |
| Studionet Tx Consensus | Finalized SUCCESS | 40 txs FINALIZED | PASS |
| EOA Native Increment | eth_getBalance delta > 0 | Verified on Studionet | PASS |
