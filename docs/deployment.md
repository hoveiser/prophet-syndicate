# Deployment & On-Chain Proofs: ProphetSyndicate Milestone v2

## 1. Network & Deployment Summary

| Parameter | Value |
|---|---|
| **Network** | GenLayer Studionet |
| **RPC Endpoint** | `https://studio.genlayer.com/api` |
| **Chain ID** | `61999` |
| **Contract Address** | `0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599` |
| **Explorer URL** | [Explorer Link](https://explorer-studio.genlayer.com/address/0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599) |
| **Runner Pin** | `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6` |
| **Deployer Address** | `0x3de43AA2f7162c80af98abe78222aE0Cdf83c506` |
| **Local Contract Size** | 37,425 bytes (< 37,500 bytes LF normalized) |
| **Baseline Reference** | `36beecc32864e53e2c634582be8fa9e3da3ac561` (Base v2) |

---

## 2. 3-Contract Live Ecosystem Topology

```
       [ ProphetSentinel v2 ] (0x3a4Ba933601c6DAd4B69ad5Ca6a18e19e0cfC468)
                 |
                 |  sync_sentinel_signal (cross-contract view, fail-closed)
                 v
       [ ProphetSyndicate v2 ] (0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599)
                 |
                 |  execute_epoch_routing -> buy_outcome_shares
                 |  initiate_grid_claim -> claim_market_winnings / claim_refund
                 |  reconcile_grid_settlement (verified PGT return delta)
                 v
       [ ProphetGrid v1 ]      (0x31C53838fF49168128D772625e34d3D2F7e11116)
```

1. **ProphetSentinel (`0x3a4Ba933601c6DAd4B69ad5Ca6a18e19e0cfC468`)**: Supplies audited ensemble probability and source authenticity driving `YES`, `NO`, or `SENTINEL_DEFENSIVE_HOLD` (`NONE`) direction and quantized 250-bps allocation sizing.
2. **ProphetSyndicate (`0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599`)**: Enforces dual-source fail-closed volatility consensus, routes active PGT to `ProphetGrid`, preserves unrouted reserve, verifies actual Grid PGT settlement returns, and attributes Senior-first waterfall claims per holder.
3. **ProphetGrid (`0x31C53838fF49168128D772625e34d3D2F7e11116`)**: Executes real on-chain market outcome positions and transfers settled PGT entitlements directly to entitled holders.

---

## 3. Domain Separation & Custody Conservation

- **Domain A (PGT)**: `senior_principal`, `junior_principal`, `epoch_holder_senior`, `epoch_holder_junior`, `entitled_pgt_balances`, `cumulative_pgt_reconciled`, and `cumulative_pgt_withdrawn`. Supports partial withdrawal (`bal - amount`) while strictly preventing withdrawals of locked epoch funds or unowned entitlements.
- **Domain B (Native GEN)**: `native_custody_balance == refundable_total + bond_total + syndicate_yield_pool_wei` (0 wei stranded residue). `withdraw_refund` performs real native transfers via `@gl.evm.contract_interface IEoaRecipient.emit_transfer`.

## 4. Verified Studionet Multi-Signer Lifecycle (`evidence/studionet_deployment.json`)

- **Finalized On-Chain Transactions**: 57 finalized Studionet transactions across deployer + Alice, Bob, and Carol (`ok: true`, `native_custody_balance: 0`, `epoch_locked_pgt: 0`, `entitled_pgt_total: 0`).
- **Epoch 1 (Market #20 / Sentinel Round #4, Timeout Refund Recovery)**: Routed 498,750,000,000,000,000 PGT at 2000 bps YES, initiated `claim_refund` upon resolution timeout, reconciled exact return of 498,750,000,000,000,000 PGT, and settled Senior (1,496,250,000,000,000,000 PGT) and Junior (997,500,000,000,000,000 PGT) claims in full.
- **Epoch 2 (Market #22 / Sentinel Round #5, Profitable Winning Payout)**: Synced audited Round #5, routed 498,750,000,000,000,000 PGT YES (`SENTINEL_ACTIVE_YES`), settled Market #22 `YES_CONFIRMED_FINAL`, reconciled verified return of 681,281,250,000,000,000 PGT (+182,531,250,000,000,000 PGT net gain), blocked unauthorized caller fee simulation (Carol), and distributed Senior-first settled PGT (1,678,781,250,000,000,000 Senior / 997,500,000,000,000,000 Junior).
- **Partial Balance Preservation**: Verified 3-step partial `withdraw_principal_pgt` progression (`100,000,000,000,000,000 -> 70,000,000,000,000,000 -> 30,000,000,000,000,000 -> 0`) and split partial `withdraw_entitled_pgt` withdrawals.
