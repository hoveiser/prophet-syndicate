# ProphetSyndicate

**Sentinel-driven 3-contract prediction market liquidity syndicate and senior / junior tranche capital router for the ProphetGrid and ProphetSentinel ecosystem.**

Liquidity providers deposit capital partitioned cleanly between Domain A (`PGT`, backed 1:1 on `ProphetGrid`) and Domain B (`Native GEN`, covering routing bonds, challenge bonds, entry fees, and refundable EOA payouts). GenLayer validators import audited swarm probability, authenticity, and Brier calibration from `ProphetSentinel`, validate dual live volatility and market depth sources, compute exact 250-bps direction and distinct Senior/Junior tranche split weights through one shared deterministic planner (`_compute_routing_plan`), execute live outcome shares on `ProphetGrid`, verify real settled PGT return deltas before attribution, and enforce strict holder-bound and partial-balance-preserving withdrawals.

| | |
|---|---|
| Deployed intelligent contract (Studionet, chain 61999) | `0x7944C0168f98F2ebe8729666072b919310b94Cd7` (open Epoch 1 live for Steward testing) |
| Tag | `milestone-v1-v04-r2` |
| Explorer | <https://explorer-studio.genlayer.com/address/0x7944C0168f98F2ebe8729666072b919310b94Cd7> |
| Live desk & login-free analytics | <https://hoveiser.github.io/prophet-syndicate/> |
| Linked ecosystem modules | ProphetSentinel `0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17`, ProphetGrid `0x31C53838fF49168128D772625e34d3D2F7e11116` |
| Previous commit / contract | `4f2bf03` (`0xf0F92FEC3D4f32EFa5CF1e907A693390E5D5bf5a`, full Epoch 2 settlement) |
| Contract source | `contracts/prophet_syndicate.py`, pinned runner `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6` |
| Frontend SDK | `genlayer-js@2.2.1` with `estimateTransactionFees` support and no hand-typed ABI overrides |
| Tests & parity | 108 direct mode tests (`pytest`), ABI + view-key parity clean (20 calls, 95 view keys, BigInt guard) |
| Evidence & reviews | `evidence/studionet_r2_live.json`, `evidence/studionet_deployment.json`, `docs/adversarial-review.md` |

## Steward Defect Remediations (Milestone v1, GenVM v0.4)

1. **Defect #1: `ProphetSentinel` Signals Drive Capital Routing & Tranche Splits**:
   - `sync_sentinel_signal(epoch_id, sentinel_round_id)` queries `ProphetSentinel.get_round` and fails closed if unaudited, zero verified forecasters, or wrong `market_id`. It records `sentinel_authenticity_bps`, `sentinel_calibrated_prob_bps`, `sentinel_brier_bps`, and `sentinel_synced_at`.
   - `execute_epoch_routing` rejects stale signals (`now - sentinel_synced_at > max(1800, to_win // 2)`), re-reads `ProphetSentinel.get_round` live, and computes distinct Senior/Junior tranche split weights (`senior_allocation_bps` capped at half band cap and weighted by `eff_conf = min(auth, brier)`; `junior_allocation_bps` capped at full band cap). It halts (`SENTINEL_DEFENSIVE_HOLD`) when `eff_conf < 5000` or probability is in the neutral deadband (`4500..5500`).
   - Exact Sentinel snapshot and computed tranche split are permanently recorded in `GridPositionRecord`.
2. **Defect #2: Verified `ProphetGrid` Return Reconciliation & Monotonic PGT Accounting**:
   - Tracks monotonic `expected_grid_pgt_balance` across deposits, deployments, reconciliations, and withdrawals.
   - `initiate_grid_claim` verifies resolved or refundable `ProphetGrid` state and snapshots `pre_claim_grid_pgt_balance` plus `expected_payout_cap`.
   - `reconcile_grid_settlement` fails closed if unresolved, shares are uncleared, or observed delta is 0 on non-loss trades. Returns are capped by `expected_payout_cap` and forced to `0` on `LOSS` so unsolicited PGT dust cannot spoof returns.
3. **Defect #3: Strict Entitled-Holder-Only Withdrawals & Custody Isolation**:
   - Every claim, refund, and withdrawal binds strictly to `gl.message.sender_address` (`withdraw_entitled_pgt`, `withdraw_principal_pgt`, `claim_epoch_entitlement`, `claim_epoch_principal_refund`, `withdraw_refund`, `claim_refundable_balance`).
   - Domain A (PGT) and Domain B (native GEN) remain isolated with exact 0-wei residue conservation (`claimable_wei + locked_bond_wei + yield_pool_wei == native_custody_balance`).

## Login-Free Public Telemetry View

The frontend renders a `Public On-Chain Telemetry & Analytics` panel with zero login or wallet connection required. It displays live `unique_depositors`, active depositor addresses, `total_epochs`, `routed_positions_count`, `reconciled_epochs_count`, `cumulative_pgt_reconciled`, `cumulative_pgt_withdrawn`, and direct `explorer-studio.genlayer.com` links. Initial page load uses 3 RPC calls (`get_custody_accounting_summary`, `eth_getBalance`, `get_holder_accounting`).

## Verification & Execution

```bash
# 1. Lint & direct tests
genvm-lint check contracts/prophet_syndicate.py
pytest -q

# 2. Frontend ABI parity & production build
python scripts/verify_frontend_abi_parity.py
npm run build --prefix frontend

# 3. Live Studionet deployment & 3-contract lifecycle (genlayer-py==0.19.2)
python scripts/deploy_studionet.py
python scripts/verify_identity.py
```
