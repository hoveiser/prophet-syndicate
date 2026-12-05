# ProphetSyndicate

**Sentinel-driven 3-contract prediction market liquidity syndicate and senior / junior tranche capital router for the ProphetGrid and ProphetSentinel ecosystem.**

Liquidity providers deposit capital partitioned cleanly between Domain A (`PGT`, backed 1:1 on `ProphetGrid`) and Domain B (`Native GEN`, covering routing bonds, challenge bonds, entry fees, and refundable EOA payouts). GenLayer validators import audited swarm probability and authenticity from `ProphetSentinel`, validate dual live volatility and market depth sources, compute exact 250-bps direction and sizing through one shared deterministic planner (`_compute_routing_plan`), execute live outcome shares on `ProphetGrid`, verify real settled PGT return deltas before attribution, and enforce strict holder-bound and partial-balance-preserving withdrawals.

| | |
|---|---|
| Deployed intelligent contract (Studionet, chain 61999) | `0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599` |
| Tag | `milestone-v2` |
| Explorer | <https://explorer-studio.genlayer.com/address/0x47Bf505568DF6f9A51574Fc8b7e119c9e85c9599> |
| Live desk | <https://hoveiser.github.io/prophet-syndicate/> |
| Linked ecosystem modules | ProphetSentinel v2 `0x3a4Ba933601c6DAd4B69ad5Ca6a18e19e0cfC468`, ProphetGrid v1 `0x31C53838fF49168128D772625e34d3D2F7e11116` |
| Baseline comparison | Base v2 (`36beecc32864e53e2c634582be8fa9e3da3ac561`, `0x0F9e290348e1500fA0800DDB89e5d770723038ef`) |
| Contract source | `contracts/prophet_syndicate.py`, 37,425 bytes LF, pinned runner `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6` |
| Tests & parity | 96 direct mode tests (`genlayer-test==0.29.2`), `genvm-lint check` clean (0 errors), frontend ABI parity clean |
| Evidence & reviews | `evidence/studionet_deployment.json`, `docs/adversarial-review.md`, `docs/deployment.md` |

## Milestone v2 Safeguards vs Base v2 (`36beecc32864e53e2c634582be8fa9e3da3ac561`)

1. **Sentinel Signal Drives Routing (`sync_sentinel_signal`, `_compute_routing_plan`, `execute_epoch_routing`)**:
   - `sync_sentinel_signal(epoch_id, sentinel_round_id)` queries `ProphetSentinel.get_round` and fails closed if the round is unaudited, has zero verified forecasters, or belongs to a different `market_id`.
   - `execute_epoch_routing` reverts if Sentinel is unsynced. Probabilities `>= 5500` bps route `YES`, `<= 4500` bps route `NO`, and neutral deadband (`4500 < prob < 5500`) or authenticity `< 5000` bps enters `SENTINEL_DEFENSIVE_HOLD` (`NONE`, `0` PGT routed). Allocation sizing combines `conviction_bps = abs(prob - 5000) * 2` and `sentinel_authenticity_bps` capped by the 250-bps volatility regime.
2. **Real Cross-Contract Lifecycle & Verified Grid Return Reconciliation (`initiate_grid_claim`, `reconcile_grid_settlement`)**:
   - `execute_epoch_routing` verifies `ProphetGrid.get_market` is open and tradeable and buys `total_routed_pgt` on the Sentinel-selected side while preserving unrouted Senior/Junior reserves.
   - `initiate_grid_claim` and `reconcile_grid_settlement` fail closed if the Grid market is unresolved, snapshot pre-claim and post-claim Grid PGT balances, record `0` return on losing trades, verify cleared shares and observed payout deltas on winning or refundable trades, and enforce strict single-count idempotency.
3. **Holder-Bound PGT Entitlements (`claim_epoch_entitlement`, `withdraw_entitled_pgt`)**:
   - Removed global shared-ledger PGT withdrawal endpoints.
   - `claim_epoch_entitlement` computes each holder's Senior-first waterfall share of `unrouted + verified_grid_return_pgt` into `entitled_pgt_balances[sender]`. `withdraw_entitled_pgt` rejects unauthorized or over-drawn callers.
4. **Partial Principal Preservation (`withdraw_principal_pgt`, `withdraw_refund`)**:
   - Idle `senior_principal` and `junior_principal` allow sequential partial withdrawals (`bal - amount`), matching partial `withdraw_entitled_pgt` and native GEN `withdraw_refund` via `IEoaRecipient.emit_transfer` with 0 wei native residue.

## Repository Map

```
contracts/prophet_syndicate.py          Milestone v2 intelligent contract (37,425 bytes)
tests/test_prophet_syndicate_direct.py  96 direct mode tests covering all safeguards
tests/conftest.py                       ProphetSentinel v2 & ProphetGrid v1 ecosystem mocks
scripts/deploy_studionet.py             Fee-aware Studionet v0.123 deploy & 3-contract live run
scripts/verify_frontend_abi_parity.py   Contract-to-frontend ABI parity verifier
scripts/verify_identity.py              Four-way LF SHA-256 identity checker
scripts/render_syndicate_briefing.py    50s 1280x720 subtitled desk briefing with stereo AAC audio
scripts/publish_milestone.py            Main, annotated tag, and gh-pages publisher
frontend/                               Institutional Syndicate Capital Desk (Vite + React + genlayer-js)
evidence/                               On-chain proof JSON (_checkpoint.json git ignored)
docs/                                   Deployment notes, adversarial review matrix, demo video
```

## Verification & Execution

```bash
# 1. Lint & direct tests (genlayer-test==0.29.2)
.venv/bin/genvm-lint check contracts/prophet_syndicate.py
.venv/bin/python -m pytest tests/ -q

# 2. Frontend ABI parity & production build
python3 scripts/verify_frontend_abi_parity.py
cd frontend && npm install && npm run build

# 3. Live Studionet deployment & 3-contract lifecycle (genlayer-py==0.19.2)
.venv-deploy/bin/python scripts/deploy_studionet.py
.venv/bin/python scripts/verify_identity.py
```
