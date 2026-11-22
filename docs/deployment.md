# Deployment & On-Chain Proofs: ProphetSyndicate Milestone v1

## 1. Network & Deployment Summary

| Parameter | Value |
|---|---|
| **Network** | GenLayer Studionet |
| **RPC Endpoint** | `https://studio.genlayer.com/api` |
| **Chain ID** | `61999` |
| **Contract Address** | `0x86F3bE8634A0eAb3168cDBBA1cE73900DEd73d9d` |
| **Explorer URL** | [Explorer Link](https://explorer-studio.genlayer.com/address/0x86F3bE8634A0eAb3168cDBBA1cE73900DEd73d9d) |
| **Runner Pin** | `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6` |
| **Deployer Address** | `0x3de43AA2f7162c80af98abe78222aE0Cdf83c506` |
| **Local Contract Size** | 37,384 bytes (< 37,500 bytes LF normalized) |
| **Local LF SHA-256** | `19cf3365a30f489f30aad07f911caf39aaedda39dd37267deb987f800d7ec71e` |
| **Finalized Transactions** | 40 (100% SUCCESS) |

---

## 2. 3-Contract Ecosystem Bridge

```
       [ ProphetSentinel ]  (0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17)
                 │
                 │  sync_sentinel_signal_for_tranche (cross-contract view)
                 ▼
       [ ProphetSyndicate ] (0x86F3bE8634A0eAb3168cDBBA1cE73900DEd73d9d)
                 │
                 │  deploy_routed_capital_to_prophet_grid (cross-contract write)
                 │  reconcile_prophet_grid_position (monotonic PGT ledger)
                 ▼
       [ ProphetGrid ]      (0x31C53838fF49168128D772625e34d3D2F7e11116)
```

1. **ProphetSentinel (`0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17`)**: Finalized swarm consensus authenticity & calibrated probability feeds epoch tranche risk routing.
2. **ProphetSyndicate (`0x86F3bE8634A0eAb3168cDBBA1cE73900DEd73d9d`)**: Routes capital across senior shield and active speculative tranches.
3. **ProphetGrid (`0x31C53838fF49168128D772625e34d3D2F7e11116`)**: Prediction market order book venue executing routed outcome positions with monotonic PGT reconciliation.

---

## 3. Dual-Source Consensus Invariants

1. **Fail-Closed Consensus (`EVIDENCE_UNAVAILABLE_FAIL_CLOSED`)**:
   - Primary Volatility Feed: `https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX`
   - Corroborating Macro Depth Feed: `https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json`
   - Reverts immediately if either feed fails or returns `< 32` characters.
2. **250-bps Discrete Grid**: Snaps volatility and tail-risk prints onto discrete 250-bps intervals.
3. **Exact Comparative Principle**: Enforces 100% validator consensus agreement across 7 derived rebalance fields.

---

## 4. Custody & Payout Conservation

- **Exact Native Partition**: `native_custody_balance == senior_commit_wei + junior_commit_wei + claimable_wei + locked_bond_wei + yield_pool_wei` (0 wei residue).
- **Monotonic PGT Ledger**: `cumulative_pgt_reconciled` vs `cumulative_pgt_withdrawn` ensures immunity against unsolicited PGT transfers.
- **Real EOA Value Dispatch**: `IEoaRecipient.emit_transfer` delivers native GEN directly to recipient wallets with complete credit preservation on revert.
