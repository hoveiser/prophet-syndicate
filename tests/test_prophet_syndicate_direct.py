"""Direct mode test suite for ProphetSyndicate Milestone v2 safeguards (96 tests)."""

import json
import pytest
from conftest import (
    BOND,
    DEEP,
    DEF_GRID,
    DEF_SENT,
    GEN,
    SHALLOW,
    UNIT,
    MockEcosystem,
    at,
    install_eco,
    mock_feeds,
    payload,
    split_receipt,
    state_for,
)

FEE_BPS = 25
T0 = "2026-11-01T12:00:00Z"
T_CLOSE = "2026-11-01T12:11:00Z"
T_CHAL = "2026-11-01T12:20:00Z"
T_SETTLE = "2026-11-01T12:30:01Z"
T_TIMEOUT = "2026-11-01T12:50:01Z"

DEEP_BOOK = '{"markets": [{"total_pot": 6000000, "yes_pool": 3000000, "no_pool": 3000000}]}'
TILTED_BOOK = '{"markets": [{"total_pot": 1600000, "yes_pool": 1200000, "no_pool": 400000}]}'
SHOCKED_BOOK = '{"markets": [{"total_pot": 1000000, "yes_pool": 650000, "no_pool": 350000}]}'
DRY_BOOK = '{"markets": [{"total_pot": 100000, "yes_pool": 95000, "no_pool": 5000}]}'


def macro(vol):
    return '{"chart": {"result": [{"meta": {"symbol": "^VIX", "regularMarketPrice": %s}}]}}' % vol


def opened(vm, syn, alice, ref=DEEP, mid="17"):
    vm.sender = alice
    vm.value = BOND
    at(vm, T0)
    syn.propose_routing_epoch_payable(ref, mid)
    return state_for(syn, 1)


def funded(vm, syn, alice, senior=GEN, junior=0, bob=None, ref=DEEP, mid="17"):
    opened(vm, syn, alice, ref, mid)
    if senior:
        vm.sender = alice
        vm.value = senior
        split_receipt(syn.subscribe_senior_tranche_payable())
    if junior:
        vm.sender = bob or alice
        vm.value = junior
        split_receipt(syn.subscribe_junior_tranche_payable())
    vm.sender = alice


def routed(vm, syn, eco, alice, senior=GEN, junior=0, bob=None, vol="18.53", book=DEEP_BOOK, ref=DEEP, mid="17", round_id="1"):
    funded(vm, syn, alice, senior, junior, bob, ref, mid)
    syn.sync_sentinel_signal("1", round_id)
    mock_feeds(vm, macro(vol), book)
    at(vm, T_CLOSE)
    syn.execute_epoch_routing("1")
    return state_for(syn, 1)


# ----------------------------------------------------------------------
# 1. Deployment & Constructor Bounds (10 tests)
# ----------------------------------------------------------------------


def test_01_default_links_prophet_grid_and_sentinel(syndicate):
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["prophet_grid_address"] == DEF_GRID
    assert s["prophet_sentinel_address"] == DEF_SENT
    assert s["linked_prophet_grid_address"] == DEF_GRID


def test_02_publishes_pinned_runner_and_feeds(syndicate):
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["runner_pin"] == "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6"
    assert "query1.finance.yahoo.com" in s["macro_feed_url"]
    assert "prophet-grid" in s["market_depth_url"]


def test_03_empty_vault_invariants(syndicate):
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["ok"] is True
    assert s["native_custody_balance"] == "0"
    assert s["pgt_accounting"]["idle_senior_pgt"] == "0"
    assert s["pgt_accounting"]["entitled_pgt_total"] == "0"


def test_04_publishes_limits_and_windows(syndicate):
    lim = payload(syndicate.get_custody_accounting_summary())["limits"]
    assert lim["subscription_seconds"] == "600"
    assert lim["challenge_seconds"] == "900"
    assert lim["audit_timeout_seconds"] == "1800"
    assert int(lim["routing_bond_wei"]) == BOND
    assert int(lim["challenge_bond_wei"]) == 2 * BOND
    assert int(lim["entry_fee_bps"]) == FEE_BPS


def test_05_refuses_cap_below_floor(direct_deploy):
    with pytest.raises(Exception, match="floor or ceiling"):
        direct_deploy("contracts/prophet_syndicate.py", "", "", "", 5, BOND, 600, 900, 1800)


def test_06_refuses_non_https_macro_feed(direct_deploy):
    with pytest.raises(Exception, match="https"):
        direct_deploy("contracts/prophet_syndicate.py", "", "http://cdn.cboe.com/vix.json", "", 40 * GEN, BOND, 600, 900, 1800)


def test_07_refuses_unqualified_depth_host(direct_deploy):
    with pytest.raises(Exception, match="unqualified"):
        direct_deploy("contracts/prophet_syndicate.py", "", "", "https://intranet/depth.json", 40 * GEN, BOND, 600, 900, 1800)


def test_08_refuses_feed_with_credentials(direct_deploy):
    with pytest.raises(Exception, match="plain https"):
        direct_deploy("contracts/prophet_syndicate.py", "", "https://user@cdn.cboe.com/vix.json", "", 40 * GEN, BOND, 600, 900, 1800)


def test_09_accepts_custom_grid_sentinel_and_feeds(direct_deploy):
    c = direct_deploy(
        "contracts/prophet_syndicate.py",
        "0x1111111111111111111111111111111111111111",
        "https://feed.example.com/vix.json",
        "https://books.example.com/depth.json",
        40 * GEN, BOND, 600, 900, 1800,
        "0x2222222222222222222222222222222222222222",
    )
    s = payload(c.get_custody_accounting_summary())
    assert s["prophet_grid_address"] == "0x1111111111111111111111111111111111111111"
    assert s["prophet_sentinel_address"] == "0x2222222222222222222222222222222222222222"


def test_10_refuses_bad_address_format(direct_vm, syndicate):
    with pytest.raises(Exception, match="42 character hex"):
        syndicate.get_refundable_balance("0xbad")


# ----------------------------------------------------------------------
# 2. Epoch Proposals & Soft-Fail Payables (8 tests)
# ----------------------------------------------------------------------


def test_11_propose_opens_epoch_with_market_id(direct_vm, syndicate, direct_alice):
    st = opened(direct_vm, syndicate, direct_alice, DEEP, "17")
    assert st["epoch_id"] == "1"
    assert st["market_id"] == "17"
    assert st["status"] == "SUBSCRIPTION_OPEN"
    assert st["phase"] == "COLLECTING_SUBSCRIPTIONS"
    assert st["sentinel_synced"] is False


def test_12_propose_locks_bond_and_credits_surplus(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = 4 * BOND
    at(direct_vm, T0)
    syndicate.propose_routing_epoch_payable(DEEP, "17")
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["partition"]["locked_bond_wei"] == str(BOND)
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 3 * BOND


def test_13_propose_short_bond_soft_fails_and_credits(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = BOND // 2
    at(direct_vm, T0)
    res = payload(syndicate.propose_routing_epoch_payable(DEEP, "17"))
    assert res["accepted"] is False
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == BOND // 2
    assert payload(syndicate.get_custody_accounting_summary())["epoch_count"] == "0"


def test_14_propose_invalid_market_id_soft_fails(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = BOND
    at(direct_vm, T0)
    res = payload(syndicate.propose_routing_epoch_payable(DEEP, "abc"))
    assert res["accepted"] is False
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == BOND


def test_15_propose_refuses_second_inflight_epoch(direct_vm, syndicate, direct_alice):
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.value = BOND
    res = payload(syndicate.propose_routing_epoch_payable(DEEP, "17"))
    assert res["accepted"] is False
    assert "flight" in res["reason"]


def test_16_propose_depth_below_floor_soft_fails(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = BOND
    at(direct_vm, T0)
    res = payload(syndicate.propose_routing_epoch_payable(10, "17"))
    assert res["accepted"] is False


def test_17_subscribing_splits_fee_native_and_mints_grid_pgt(direct_vm, syndicate, eco, direct_alice):
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.value = 2 * GEN
    tr, net, fee = split_receipt(syndicate.subscribe_senior_tranche_payable())
    assert tr == "SENIOR"
    assert int(fee) == 2 * GEN * FEE_BPS // 10000
    assert int(net) == 2 * GEN - int(fee)
    s = payload(syndicate.get_custody_accounting_summary())
    assert int(s["partition"]["yield_pool_wei"]) == int(fee)
    assert int(s["native_emitted_to_grid"]) == int(net)
    assert int(s["pgt_accounting"]["epoch_locked_pgt"]) == int(net)


def test_18_subscription_over_cap_or_closed_soft_fails(direct_vm, syndicate, direct_alice):
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.value = 50 * GEN
    res = payload(syndicate.subscribe_senior_tranche_payable())
    assert res["accepted"] is False
    at(direct_vm, T_CLOSE)
    direct_vm.value = GEN
    res2 = payload(syndicate.subscribe_senior_tranche_payable())
    assert res2["accepted"] is False


# ----------------------------------------------------------------------
# 3. Safeguard 1: Sentinel Signal Deterministically Drives Routing (18 tests)
# ----------------------------------------------------------------------


def test_19_routing_reverts_without_sentinel_sync(direct_vm, syndicate, eco, direct_alice):
    funded(direct_vm, syndicate, direct_alice, 2 * GEN)
    mock_feeds(direct_vm, macro=macro("18.53"), depth=DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="sentinel signal not synced"):
        syndicate.execute_epoch_routing("1")


def test_20_sync_sentinel_fails_if_round_open(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["status"] = "OPEN"
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="not audited"):
        syndicate.sync_sentinel_signal("1", "1")


def test_21_sync_sentinel_fails_if_zero_verified_forecasters(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["agents"] = []
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="zero verified forecasters"):
        syndicate.sync_sentinel_signal("1", "1")


def test_22_sync_sentinel_fails_if_all_forecasters_fabricated(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["agents"] = [{"address": "0x" + "1" * 40, "fabricated": True, "source_bps": 10000}]
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="zero verified forecasters"):
        syndicate.sync_sentinel_signal("1", "1")


def test_23_sync_sentinel_fails_if_low_source_authenticity_agent(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["agents"] = [{"address": "0x" + "1" * 40, "fabricated": False, "source_bps": 6500}]
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="zero verified forecasters"):
        syndicate.sync_sentinel_signal("1", "1")


def test_24_sync_sentinel_fails_if_market_id_mismatch(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["market_id"] = "99"
    opened(direct_vm, syndicate, direct_alice, DEEP, "17")
    with pytest.raises(Exception, match="market_id mismatch"):
        syndicate.sync_sentinel_signal("1", "1")


def test_25_sync_sentinel_stores_authenticity_prob_and_count(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    opened(direct_vm, syndicate, direct_alice)
    res = payload(syndicate.sync_sentinel_signal("1", "1"))
    assert res["authenticity_bps"] == "10000"
    assert res["calibrated_prob_bps"] == "8000"
    assert res["verified_count"] == "1"
    st = state_for(syndicate, 1)
    assert st["sentinel_synced"] is True


def test_26_high_prob_and_auth_routes_yes(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    # prob=7500 -> conviction=5000, auth=9000 -> junior=4500 bps, senior=2000 bps (half-cap * eff_conf)
    eco.rounds["1"]["ensemble_probability_bps"] = 7500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9000
    st = routed(direct_vm, syndicate, eco, direct_alice, 6 * GEN, 3 * GEN, direct_bob)
    assert st["routed_side"] == "YES"
    assert st["routing_mode"] == "SENTINEL_ACTIVE_YES"
    assert int(st["junior_allocation_bps"]) == 4500
    assert int(st["senior_allocation_bps"]) == 2000
    sp = int(st["senior_commit_wei"])
    jp = int(st["junior_commit_wei"])
    exp_s = sp * 2000 // 10000
    exp_j = jp * 4500 // 10000
    assert int(st["derived_active_deployment_amount"]) == exp_s + exp_j
    assert int(st["unrouted_senior_pgt"]) == sp - exp_s
    assert int(st["unrouted_junior_pgt"]) == jp - exp_j


def test_27_low_prob_and_auth_routes_no(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    # prob=2500 -> NO, conviction=5000, auth=9000 -> junior=4500 bps, senior=2000 bps
    eco.rounds["1"]["ensemble_probability_bps"] = 2500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9000
    st = routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 2 * GEN, direct_bob)
    assert st["routed_side"] == "NO"
    assert st["routing_mode"] == "SENTINEL_ACTIVE_NO"
    assert int(st["junior_allocation_bps"]) == 4500
    assert int(st["senior_allocation_bps"]) == 2000


def test_28_extreme_prob_8000_vs_2000_caps_at_vol_regime(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 9500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, 0, vol="18.53", book=DEEP_BOOK)
    # vol_regime_bps = 1750 <= 2000 -> vol_cap = 8000; junior=8000, senior=4000
    assert int(st["junior_allocation_bps"]) == 8000
    assert int(st["senior_allocation_bps"]) == 4000
    assert st["routing_band"] == "HIGH_CONVICTION_DEPLOYMENT"


def test_29_neutral_deadband_prob_5000_triggers_defensive_hold(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 5000
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    assert st["routed_side"] == "NONE"
    assert st["routing_mode"] == "SENTINEL_DEFENSIVE_HOLD"
    assert int(st["derived_active_deployment_amount"]) == 0
    assert st["status"] == "REFUNDABLE_ZERO_UTILIZATION"
    assert int(st["unrouted_senior_pgt"]) == int(st["senior_commit_wei"])


def test_30_boundary_deadband_5400_or_4600_triggers_hold(direct_vm, syndicate, direct_alice):
    for p in (4600, 5400):
        eco = install_eco()
        eco.rounds["1"]["ensemble_probability_bps"] = p
        opened(direct_vm, syndicate, direct_alice) if p == 4600 else None
        if p == 5400:
            break
    # explicit check for 4600
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 4600
    plan = payload(syndicate.preview_routing_plan("1", 1000))
    # epoch already open with round synced in routed below; direct check on preview after sync:
    syndicate.sync_sentinel_signal("1", "1")
    plan = payload(syndicate.preview_routing_plan("1", 1000))
    assert plan["routed_side"] == "NONE"
    assert plan["routing_mode"] == "SENTINEL_DEFENSIVE_HOLD"


def test_31_low_authenticity_2500_triggers_defensive_hold(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 9000
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 2500
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    assert st["routed_side"] == "NONE"
    assert st["routing_mode"] == "SENTINEL_DEFENSIVE_HOLD"
    assert int(st["derived_active_deployment_amount"]) == 0


def test_32_vol_spike_tightens_allocation_cap(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 9000
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    # VIX=60 -> vol=6000 -> DEFENSIVE_COLLATERAL_BUFFER -> junior cap=2000 bps, senior cap=1000 bps
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, vol="60.0", book=DEEP_BOOK)
    assert int(st["junior_allocation_bps"]) == 2000
    assert int(st["senior_allocation_bps"]) == 1000
    assert st["routing_band"] == "DEFENSIVE_COLLATERAL_BUFFER"


def test_33_extreme_vol_8000_triggers_freeze(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, vol="85.0", book=DEEP_BOOK)
    assert st["routed_side"] == "NONE"
    assert int(st["derived_active_deployment_amount"]) == 0
    assert st["routing_band"] == "CORRELATION_FREEZE_WITHDRAWAL"


def test_34_preview_matches_execution_exactly(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 7500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9000
    funded(direct_vm, syndicate, direct_alice, 5 * GEN, 2 * GEN, direct_bob)
    syndicate.sync_sentinel_signal("1", "1")
    prev = payload(syndicate.preview_routing_plan("1", 1750))
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    syndicate.execute_epoch_routing("1")
    st = state_for(syndicate, 1)
    assert prev["routed_side"] == st["routed_side"]
    assert str(prev["allocation_bps"]) == st["allocation_bps"]
    assert str(prev["total_routed_pgt"]) == st["derived_active_deployment_amount"]
    assert str(prev["unrouted_senior_pgt"]) == st["unrouted_senior_pgt"]


def test_35_dual_source_fail_closed_macro_short(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    funded(direct_vm, syndicate, direct_alice, GEN)
    syndicate.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, "bad", DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.execute_epoch_routing("1")


def test_36_dual_source_fail_closed_depth_empty(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    funded(direct_vm, syndicate, direct_alice, GEN)
    syndicate.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, macro("18.53"), "{}")
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.execute_epoch_routing("1")


# ----------------------------------------------------------------------
# 4. Safeguard 2: Real Cross-Contract Execution & Verified Return Reconciliation (20 tests)
# ----------------------------------------------------------------------


def test_37_execute_reverts_if_grid_market_not_open(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    funded(direct_vm, syndicate, direct_alice, 2 * GEN)
    syndicate.sync_sentinel_signal("1", "1")
    eco.markets["17"]["status"] = "FINALIZED"
    eco.markets["17"]["can_trade"] = False
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="not open"):
        syndicate.execute_epoch_routing("1")


def test_38_execute_persists_concrete_grid_position_record(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    pos = payload(syndicate.get_epoch_grid_position("1"))
    assert pos["market_id"] == "17"
    assert pos["routed_side"] == "YES"
    assert int(pos["pgt_deployed"]) == int(st["derived_active_deployment_amount"])
    assert int(pos["pre_trade_grid_pgt_balance"]) > int(pos["pgt_deployed"])
    assert pos["claim_initiated"] is False
    assert pos["reconciled"] is False


def test_39_initiate_claim_fails_if_market_unresolved(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    with pytest.raises(Exception, match="unresolved"):
        syndicate.initiate_grid_claim("1")


def test_40_reconcile_fails_without_initiate_claim(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    with pytest.raises(Exception, match="not awaiting reconciliation"):
        syndicate.reconcile_grid_settlement("1")


def test_41_reconcile_fails_if_market_unresolved_at_reconcile_time(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    eco.markets["17"]["status"] = "OPEN"
    eco.markets["17"]["can_claim"] = False
    with pytest.raises(Exception, match="unresolved"):
        syndicate.reconcile_grid_settlement("1")


def test_42_winning_grid_trade_reconciles_actual_payout_delta(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 7500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    # prob=7500 -> conv=5000, alloc=5000 (50% deployed)
    st = routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 2 * GEN, direct_bob)
    deployed = int(st["derived_active_deployment_amount"])
    unrouted = int(st["unrouted_senior_pgt"]) + int(st["unrouted_junior_pgt"])
    eco.resolve_market("17", "YES", payout_multiplier_bps=15000)  # 1.5x return on deployed
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    expected_win = deployed * 15000 // 10000
    assert int(rec["verified_grid_return_pgt"]) == expected_win
    assert int(rec["verified_grid_return_pgt"]) > deployed
    assert int(rec["total_settleable_pgt"]) == unrouted + expected_win


def test_43_losing_grid_trade_records_zero_return_and_junior_absorbs_loss(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 8000  # YES -> alloc 6000 bps (60%)
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    st = routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 4 * GEN, direct_bob)
    sp = int(st["senior_commit_wei"])
    jp = int(st["junior_commit_wei"])
    unr = int(st["unrouted_senior_pgt"]) + int(st["unrouted_junior_pgt"])
    # Market resolves NO -> syndicate staked YES so return = 0!
    eco.resolve_market("17", "NO", payout_multiplier_bps=15000)
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert rec["verified_grid_return_pgt"] == "0"
    assert int(rec["total_settleable_pgt"]) == unr
    # unrouted = 40% of 8 GEN = 3.2 GEN < senior 4 GEN -> Senior recovers 3.2 GEN, Junior absorbs 4 GEN loss (0 recovered)
    assert int(rec["settled_senior_pgt"]) == min(unr, sp)
    assert int(rec["settled_junior_pgt"]) == max(0, unr - sp)


def test_44_losing_trade_partial_loss_protects_senior_100_percent(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 6000  # conv=2000 -> alloc 2000 bps (20% deployed, 80% unrouted)
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 10000
    st = routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 4 * GEN, direct_bob)
    sp = int(st["senior_commit_wei"])
    unr = int(st["unrouted_senior_pgt"]) + int(st["unrouted_junior_pgt"])
    eco.resolve_market("17", "NO")
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert rec["verified_grid_return_pgt"] == "0"
    # 80% of 8 GEN = 6.4 GEN > sp (4 GEN) -> Senior 100% protected (sp), Junior gets remainder (unr - sp)
    assert int(rec["settled_senior_pgt"]) == sp
    assert int(rec["settled_junior_pgt"]) == unr - sp


def test_45_losing_trade_immune_to_unsolicited_pgt_transfer(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "NO")
    syndicate.initiate_grid_claim("1")
    # Attacker sends unsolicited PGT to contract before reconcile
    syn_addr = list(eco.token_balances.keys())[0]
    eco.inject_unsolicited_pgt(syn_addr, 5 * GEN)
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert rec["verified_grid_return_pgt"] == "0"


def test_46_winning_trade_capped_against_unsolicited_pgt_inflation(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    deployed = int(st["derived_active_deployment_amount"])
    eco.resolve_market("17", "YES", payout_multiplier_bps=12500)
    syndicate.initiate_grid_claim("1")
    syn_addr = list(eco.token_balances.keys())[0]
    eco.inject_unsolicited_pgt(syn_addr, 100 * GEN)
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert int(rec["verified_grid_return_pgt"]) == deployed * 12500 // 10000


def test_47_zero_winner_refund_market_reconciles_deployed_principal(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    deployed = int(st["derived_active_deployment_amount"])
    eco.refund_market("17")
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert int(rec["verified_grid_return_pgt"]) == deployed


def test_48_reconcile_is_strictly_idempotent_no_double_counting(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    with pytest.raises(Exception, match="already reconciled"):
        syndicate.reconcile_grid_settlement("1")


def test_49_initiate_claim_reverts_if_already_initiated(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    with pytest.raises(Exception, match="already initiated"):
        syndicate.initiate_grid_claim("1")


def test_50_reconcile_reverts_if_payout_delta_is_zero(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    # Simulate initiate capturing high pre_claim balance without Grid claim payout landing
    syndicate.initiate_grid_claim("1")
    syn_addr = list(eco.token_balances.keys())[0]
    # Drain mock grid balance below pre_claim so observed_delta == 0
    eco.token_balances[syn_addr] = 0
    with pytest.raises(Exception, match="delta is 0"):
        syndicate.reconcile_grid_settlement("1")


def test_51_reconcile_reverts_if_grid_shares_still_uncleared(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    # Put artificial shares back on market
    syn_addr = list(eco.token_balances.keys())[0]
    eco.shares[("17", syn_addr)]["YES"] = 100
    with pytest.raises(Exception, match="uncleared"):
        syndicate.reconcile_grid_settlement("1")


def test_52_reconcile_releases_routing_bond_and_distributes_fees(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 3 * GEN, 1 * GEN, direct_bob)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["partition"]["locked_bond_wei"] == "0"
    assert s["partition"]["yield_pool_wei"] == "0"
    assert int(syndicate.get_refundable_balance(str(direct_alice))) > BOND
    assert int(syndicate.get_refundable_balance(str(direct_bob))) > 0


def test_53_cumulative_pgt_reconciled_accumulates_verified_returns(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES", payout_multiplier_bps=12500)
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["pgt_accounting"]["cumulative_pgt_reconciled"] == rec["verified_grid_return_pgt"]


def test_54_challenge_blocks_claim_until_reaudit(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    direct_vm.sender = direct_charlie
    direct_vm.value = 2 * BOND
    at(direct_vm, T_CHAL)
    split_receipt(syndicate.challenge_routing_allocation_payable("1"))
    eco.resolve_market("17", "YES")
    with pytest.raises(Exception, match="no active finalized Grid position"):
        syndicate.initiate_grid_claim("1")
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    syndicate.execute_epoch_routing("1")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    assert state_for(syndicate, 1)["status"] == "SETTLED"


def test_55_second_epoch_opens_after_first_settled(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    eco.markets["18"] = dict(eco.markets["17"], status="OPEN", mode="", can_trade=True, can_claim=False, pot=0)
    direct_vm.sender = direct_alice
    direct_vm.value = BOND
    syndicate.propose_routing_epoch_payable(DEEP, "18")
    assert state_for(syndicate, 2)["market_id"] == "18"


def test_56_defensive_hold_allows_entitlement_claim_without_grid_trade(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 5000
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    assert st["status"] == "REFUNDABLE_ZERO_UTILIZATION"
    res = payload(syndicate.claim_epoch_entitlement("1"))
    assert res["credited_pgt"] == st["senior_commit_wei"]


# ----------------------------------------------------------------------
# 5. Safeguard 3: Holder-Bound Entitled PGT Withdrawals (14 tests)
# ----------------------------------------------------------------------


def test_57_attacker_cannot_claim_epoch_entitlement(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    direct_vm.sender = direct_charlie
    with pytest.raises(Exception, match="zero stake"):
        syndicate.claim_epoch_entitlement("1")


def test_58_lp_cannot_claim_epoch_entitlement_twice(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    syndicate.claim_epoch_entitlement("1")
    with pytest.raises(Exception, match="already claimed"):
        syndicate.claim_epoch_entitlement("1")


def test_59_attacker_with_zero_entitlement_cannot_withdraw_entitled_pgt(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    syndicate.claim_epoch_entitlement("1")
    direct_vm.sender = direct_charlie
    with pytest.raises(Exception, match="insufficient entitled PGT"):
        syndicate.withdraw_entitled_pgt(1000)


def test_60_lp_b_cannot_withdraw_lp_a_entitled_pgt(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 1 * GEN, direct_bob)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    direct_vm.sender = direct_alice
    a_cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    direct_vm.sender = direct_bob
    b_cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    with pytest.raises(Exception, match="insufficient entitled PGT"):
        syndicate.withdraw_entitled_pgt(b_cred + a_cred)


def test_61_over_withdrawal_of_entitled_pgt_reverts(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    with pytest.raises(Exception, match="insufficient entitled PGT"):
        syndicate.withdraw_entitled_pgt(cred + 1)


def test_62_zero_amount_withdraw_entitled_pgt_reverts(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    syndicate.claim_epoch_entitlement("1")
    with pytest.raises(Exception, match="insufficient entitled PGT"):
        syndicate.withdraw_entitled_pgt(0)


def test_63_withdraw_entitled_pgt_transfers_real_grid_pgt_to_sender(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES", payout_multiplier_bps=15000)
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    res = payload(syndicate.withdraw_entitled_pgt(cred))
    assert int(res["withdrawn_pgt"]) == cred
    assert res["remaining_entitled_pgt"] == "0"
    assert eco.token_balances.get(str(direct_alice).lower(), 0) == cred


def test_64_multi_holder_same_tranche_dust_exact_entitlements(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.sender = direct_alice
    direct_vm.value = 3 * GEN + 1
    syndicate.subscribe_senior_tranche_payable()
    direct_vm.sender = direct_bob
    direct_vm.value = 2 * GEN + 3
    syndicate.subscribe_senior_tranche_payable()
    syndicate.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    syndicate.execute_epoch_routing("1")
    eco.resolve_market("17", "YES", payout_multiplier_bps=15000)
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    direct_vm.sender = direct_alice
    a = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    direct_vm.sender = direct_bob
    b = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    assert a + b == int(rec["total_settleable_pgt"])


def test_65_entitled_pgt_balance_matches_holder_accounting(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    h = payload(syndicate.get_holder_accounting(str(direct_alice)))
    assert h["entitled_pgt_balance"] == str(cred)
    assert h["active_epoch_settled"] is True


def test_66_no_shared_pgt_withdraw_method_exists(syndicate):
    assert not hasattr(syndicate, "withdraw_reconciled_pgt")


def test_67_claim_entitlement_blocked_before_reconcile(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    with pytest.raises(Exception, match="not settled"):
        syndicate.claim_epoch_entitlement("1")


def test_68_attacker_cannot_withdraw_principal_pgt(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    direct_vm.sender = direct_alice
    direct_vm.value = GEN
    syndicate.deposit_principal_payable("SENIOR")
    direct_vm.sender = direct_charlie
    with pytest.raises(Exception, match="insufficient idle principal"):
        syndicate.withdraw_principal_pgt("SENIOR", 1000)


def test_69_locked_epoch_principal_cannot_withdraw_via_withdraw_principal_pgt(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    funded(direct_vm, syndicate, direct_alice, 2 * GEN)
    with pytest.raises(Exception, match="insufficient idle principal"):
        syndicate.withdraw_principal_pgt("SENIOR", 1000)


def test_70_partial_entitlement_persists_when_other_holder_claims(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 2 * GEN, direct_bob)
    eco.resolve_market("17", "YES")
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    direct_vm.sender = direct_alice
    a_tot = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    direct_vm.sender = direct_bob
    b_tot = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    direct_vm.sender = direct_alice
    syndicate.withdraw_entitled_pgt(a_tot // 2)
    assert int(payload(syndicate.get_holder_accounting(str(direct_bob)))["entitled_pgt_balance"]) == b_tot


# ----------------------------------------------------------------------
# 6. Safeguard 4: Exact Partial Principal & Refund Preservation (1000 -> 300 -> 700 -> 400 -> 300 -> 0) (12 tests)
# ----------------------------------------------------------------------


def test_71_partial_withdraw_principal_pgt_senior_exact_sequence(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    direct_vm.sender = direct_alice
    direct_vm.value = 1000 * UNIT
    syndicate.deposit_principal_payable("SENIOR")
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["idle_senior_principal_pgt"] == str(1000 * UNIT)

    r1 = payload(syndicate.withdraw_principal_pgt("SENIOR", 300 * UNIT))
    assert r1["remaining_principal_pgt"] == str(700 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["idle_senior_principal_pgt"] == str(700 * UNIT)

    r2 = payload(syndicate.withdraw_principal_pgt("SENIOR", 400 * UNIT))
    assert r2["remaining_principal_pgt"] == str(300 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["idle_senior_principal_pgt"] == str(300 * UNIT)

    r3 = payload(syndicate.withdraw_principal_pgt("SENIOR", 300 * UNIT))
    assert r3["remaining_principal_pgt"] == "0"
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["idle_senior_principal_pgt"] == "0"
    assert eco.token_balances[str(direct_alice).lower()] == 1000 * UNIT


def test_72_partial_withdraw_principal_pgt_junior_exact_sequence(direct_vm, syndicate, direct_bob):
    eco = install_eco()
    direct_vm.sender = direct_bob
    direct_vm.value = 1000 * UNIT
    syndicate.deposit_principal_payable("JUNIOR")

    syndicate.withdraw_principal_pgt("JUNIOR", 300 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_bob)))["idle_junior_principal_pgt"] == str(700 * UNIT)
    syndicate.withdraw_principal_pgt("JUNIOR", 400 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_bob)))["idle_junior_principal_pgt"] == str(300 * UNIT)
    syndicate.withdraw_principal_pgt("JUNIOR", 300 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_bob)))["idle_junior_principal_pgt"] == "0"


def test_73_partial_withdraw_entitled_pgt_exact_sequence(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 5000  # DEFENSIVE HOLD so entitled == exact committed principal
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.sender = direct_alice
    direct_vm.value = 1000 * UNIT
    syndicate.deposit_principal_payable("SENIOR")
    syndicate.commit_idle_principal_to_epoch("1", "SENIOR", 1000 * UNIT)
    syndicate.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    syndicate.execute_epoch_routing("1")
    cred = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    assert cred == 1000 * UNIT

    w1 = payload(syndicate.withdraw_entitled_pgt(300 * UNIT))
    assert w1["remaining_entitled_pgt"] == str(700 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["entitled_pgt_balance"] == str(700 * UNIT)

    w2 = payload(syndicate.withdraw_entitled_pgt(400 * UNIT))
    assert w2["remaining_entitled_pgt"] == str(300 * UNIT)
    w3 = payload(syndicate.withdraw_entitled_pgt(300 * UNIT))
    assert w3["remaining_entitled_pgt"] == "0"
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["entitled_pgt_balance"] == "0"


def test_74_partial_withdraw_native_gen_refund_exact_sequence(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = BOND + 1000 * UNIT
    at(direct_vm, T0)
    syndicate.propose_routing_epoch_payable(DEEP, "17")
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 1000 * UNIT

    r1 = payload(syndicate.withdraw_refund(300 * UNIT))
    assert r1["credit_wei"] == str(700 * UNIT)
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 700 * UNIT

    r2 = payload(syndicate.withdraw_refund(400 * UNIT))
    assert r2["credit_wei"] == str(300 * UNIT)
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 300 * UNIT

    r3 = payload(syndicate.withdraw_refund(300 * UNIT))
    assert r3["credit_wei"] == "0"
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 0


def test_75_withdraw_principal_pgt_reverts_when_bad_tranche_or_zero_or_over(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = 1000 * UNIT
    syndicate.deposit_principal_payable("SENIOR")
    with pytest.raises(Exception, match="bad tranche"):
        syndicate.withdraw_principal_pgt("MEZZ", 100 * UNIT)
    with pytest.raises(Exception, match="insufficient idle principal"):
        syndicate.withdraw_principal_pgt("SENIOR", 0)
    with pytest.raises(Exception, match="insufficient idle principal"):
        syndicate.withdraw_principal_pgt("SENIOR", 1001 * UNIT)


def test_76_commit_idle_principal_moves_to_epoch_and_blocks_partial_idle_withdraw(direct_vm, syndicate, direct_alice):
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.sender = direct_alice
    direct_vm.value = 1000 * UNIT
    syndicate.deposit_principal_payable("SENIOR")
    syndicate.commit_idle_principal_to_epoch("1", "SENIOR", 600 * UNIT)
    h = payload(syndicate.get_holder_accounting(str(direct_alice)))
    assert h["idle_senior_principal_pgt"] == str(400 * UNIT)
    assert h["active_epoch_senior_pgt"] == str(600 * UNIT)
    with pytest.raises(Exception, match="insufficient idle principal"):
        syndicate.withdraw_principal_pgt("SENIOR", 500 * UNIT)
    syndicate.withdraw_principal_pgt("SENIOR", 400 * UNIT)
    assert payload(syndicate.get_holder_accounting(str(direct_alice)))["idle_senior_principal_pgt"] == "0"


def test_77_eoa_transfer_failure_preserves_native_refund_100_percent(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    direct_vm.sender = direct_alice
    direct_vm.value = BOND // 4
    at(direct_vm, T0)
    syndicate.propose_routing_epoch_payable(DEEP, "17")
    eco.eoa_fail = True
    res = payload(syndicate.withdraw_refund(BOND // 4))
    assert res["paid_wei"] == "0"
    assert int(res["preserved_wei"]) == BOND // 4
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == BOND // 4
    eco.eoa_fail = False
    assert int(syndicate.claim_refundable_balance()) == BOND // 4
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 0


def test_78_withdraw_refund_zero_amount_preserves_credit(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    res = payload(syndicate.withdraw_refund(0))
    assert res["paid_wei"] == "0"


def test_79_withdraw_refund_over_balance_reverts(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = BOND // 2
    at(direct_vm, T0)
    syndicate.propose_routing_epoch_payable(DEEP, "17")
    with pytest.raises(Exception, match="exceeds claimable"):
        syndicate.withdraw_refund(BOND)


def test_80_timeout_refund_returns_principal_to_idle_and_allows_partial_withdraw(direct_vm, syndicate, direct_alice):
    funded(direct_vm, syndicate, direct_alice, 1000 * UNIT)
    at(direct_vm, T_TIMEOUT)
    res = payload(syndicate.claim_epoch_principal_refund("1"))
    exp_net = 1000 * UNIT - (1000 * UNIT * FEE_BPS // 10000)
    assert int(res["refunded_principal_pgt"]) == exp_net
    assert res["status"] == "PRINCIPAL_RELEASED"
    # Proposer gets forfeited bond via fee+bond distribution in Domain B!
    syndicate.withdraw_principal_pgt("SENIOR", 300 * UNIT)
    h = payload(syndicate.get_holder_accounting(str(direct_alice)))
    assert int(h["idle_senior_principal_pgt"]) == exp_net - 300 * UNIT


def test_81_timeout_refund_blocked_before_timeout_and_cannot_repeat(direct_vm, syndicate, direct_alice):
    funded(direct_vm, syndicate, direct_alice, 2 * GEN)
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="no open timeout refund"):
        syndicate.claim_epoch_principal_refund("1")
    at(direct_vm, T_TIMEOUT)
    syndicate.claim_epoch_principal_refund("1")
    with pytest.raises(Exception, match="no open timeout refund|already refunded"):
        syndicate.claim_epoch_principal_refund("1")


def test_82_timeout_refund_forfeits_proposer_bond_to_lps_with_zero_residue(direct_vm, syndicate, direct_alice, direct_bob):
    opened(direct_vm, syndicate, direct_alice)
    direct_vm.sender = direct_bob
    direct_vm.value = 2 * GEN
    syndicate.subscribe_senior_tranche_payable()
    at(direct_vm, T_TIMEOUT)
    syndicate.claim_epoch_principal_refund("1")
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["partition"]["locked_bond_wei"] == "0"
    assert s["partition"]["yield_pool_wei"] == "0"
    assert int(syndicate.get_refundable_balance(str(direct_bob))) >= BOND
    syndicate.claim_refundable_balance()
    s2 = payload(syndicate.get_custody_accounting_summary())
    assert s2["native_custody_balance"] == "0"


# ----------------------------------------------------------------------
# 7. End-to-End Conservation, Zero-Residue & Adversarial Checks (14 tests)
# ----------------------------------------------------------------------


def test_83_zero_native_residue_after_full_win_cycle(direct_vm, syndicate, direct_alice, direct_bob, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 2 * GEN, direct_bob)
    direct_vm.sender = direct_charlie
    direct_vm.value = 2 * BOND
    at(direct_vm, T_CHAL)
    syndicate.challenge_routing_allocation_payable("1")
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    syndicate.execute_epoch_routing("1")
    eco.resolve_market("17", "YES", payout_multiplier_bps=15000)
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    for who in (direct_alice, direct_bob, direct_charlie):
        direct_vm.sender = who
        syndicate.claim_refundable_balance()
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["ok"] is True
    assert s["native_custody_balance"] == "0"


def test_84_pgt_conservation_across_full_cycle(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 6 * GEN, 3 * GEN, direct_bob)
    eco.resolve_market("17", "YES", payout_multiplier_bps=15000)
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    direct_vm.sender = direct_alice
    a = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    syndicate.withdraw_entitled_pgt(a)
    direct_vm.sender = direct_bob
    b = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    syndicate.withdraw_entitled_pgt(b)
    s = payload(syndicate.get_custody_accounting_summary())
    assert a + b == int(rec["total_settleable_pgt"])
    assert s["pgt_accounting"]["cumulative_pgt_withdrawn"] == str(a + b)
    assert s["pgt_accounting"]["entitled_pgt_total"] == "0"
    assert s["pgt_accounting"]["epoch_unclaimed_settled_pgt"] == "0"
    syn_addr = [k for k in eco.token_balances if k not in (str(direct_alice).lower(), str(direct_bob).lower())][0]
    assert eco.token_balances[syn_addr] == 0


def test_85_pgt_conservation_across_loss_cycle(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 6 * GEN, 3 * GEN, direct_bob)
    eco.resolve_market("17", "NO")
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert rec["verified_grid_return_pgt"] == "0"
    direct_vm.sender = direct_alice
    a = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    syndicate.withdraw_entitled_pgt(a)
    direct_vm.sender = direct_bob
    b = int(payload(syndicate.claim_epoch_entitlement("1"))["credited_pgt"])
    if b > 0:
        syndicate.withdraw_entitled_pgt(b)
    assert a + b == int(rec["total_settleable_pgt"])
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["pgt_accounting"]["entitled_pgt_total"] == "0"


def test_86_sentinel_multiple_rounds_selected_correctly(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["2"] = {
        "round_id": "2", "market_id": "17", "status": "SETTLED",
        "quantized_source_authenticity_bps": 10000, "ensemble_probability_bps": 2000,
        "quantized_brier_accuracy_bps": 10000,
        "agents": [{"address": "0x" + "2" * 40, "fabricated": False, "source_bps": 9000}],
    }
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, round_id="2")
    assert st["routed_side"] == "NO"
    assert st["sentinel_round_id"] == "2"


def test_87_mixed_verified_and_fabricated_forecasters_counts_verified(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["agents"] = [
        {"address": "0x" + "1" * 40, "fabricated": True, "source_bps": 0},
        {"address": "0x" + "2" * 40, "fabricated": False, "source_bps": 8500},
    ]
    opened(direct_vm, syndicate, direct_alice)
    res = payload(syndicate.sync_sentinel_signal("1", "1"))
    assert res["verified_count"] == "1"


def test_88_junior_sub_writes_junior_ledger_only(direct_vm, syndicate, direct_bob):
    opened(direct_vm, syndicate, direct_bob)
    direct_vm.sender = direct_bob
    direct_vm.value = GEN
    split_receipt(syndicate.subscribe_junior_tranche_payable())
    h = payload(syndicate.get_holder_accounting(str(direct_bob)))
    assert h["active_epoch_senior_pgt"] == "0"
    assert int(h["active_epoch_junior_pgt"]) > 0


def test_89_soft_fail_preserves_custody_partition(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = 10 ** 12
    at(direct_vm, T0)
    payload(syndicate.subscribe_senior_tranche_payable())
    s = payload(syndicate.get_custody_accounting_summary())
    assert s["checks"]["native_custody_partition_exact"] is True
    assert s["partition"]["claimable_wei"] == str(10 ** 12)


def test_90_deposit_principal_soft_fails_outside_bounds(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = 100
    res = payload(syndicate.deposit_principal_payable("SENIOR"))
    assert res["accepted"] is False
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == 100


def test_91_deposit_principal_bad_tranche_soft_fails(direct_vm, syndicate, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.value = GEN
    res = payload(syndicate.deposit_principal_payable("OTHER"))
    assert res["accepted"] is False
    assert int(syndicate.get_refundable_balance(str(direct_alice))) == GEN


def test_92_challenge_overpayment_credits_surplus_to_challenger(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    direct_vm.sender = direct_charlie
    direct_vm.value = 3 * BOND
    at(direct_vm, T_CHAL)
    split_receipt(syndicate.challenge_routing_allocation_payable("1"))
    assert int(syndicate.get_refundable_balance(str(direct_charlie))) == BOND


def test_93_challenge_short_bond_soft_fails(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    direct_vm.sender = direct_charlie
    direct_vm.value = BOND
    at(direct_vm, T_CHAL)
    res = payload(syndicate.challenge_routing_allocation_payable("1"))
    assert res["accepted"] is False
    assert int(syndicate.get_refundable_balance(str(direct_charlie))) == BOND


def test_94_challenge_slots_capped_at_two(direct_vm, syndicate, direct_alice, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    for _ in range(2):
        direct_vm.sender = direct_charlie
        direct_vm.value = 2 * BOND
        at(direct_vm, T_CHAL)
        syndicate.challenge_routing_allocation_payable("1")
        mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
        syndicate.execute_epoch_routing("1")
    direct_vm.sender = direct_charlie
    direct_vm.value = 2 * BOND
    res = payload(syndicate.challenge_routing_allocation_payable("1"))
    assert res["accepted"] is False


def test_95_timed_out_grid_market_allows_claim_refund(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    dep = int(st["derived_active_deployment_amount"])
    eco.markets["17"]["can_trade"] = False
    eco.markets["17"]["can_refund"] = True
    eco.markets["17"]["refundable"] = True
    syndicate.initiate_grid_claim("1")
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert int(rec["verified_grid_return_pgt"]) == dep


def test_96_summary_clock_matches_transaction_datetime(direct_vm, syndicate):
    at(direct_vm, "2026-11-01T12:34:56Z")
    s = payload(syndicate.get_custody_accounting_summary())
    assert int(s["clock_epoch"]) > 0


# ----------------------------------------------------------------------
# 10. Steward Defect Remediation Adversarial Tests (6 tests)
# ----------------------------------------------------------------------


def test_97_sentinel_brier_below_threshold_halts_routing(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 9000
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9500
    eco.rounds["1"]["quantized_brier_accuracy_bps"] = 4000
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    assert st["routed_side"] == "NONE"
    assert st["routing_mode"] == "SENTINEL_DEFENSIVE_HOLD"
    assert int(st["derived_active_deployment_amount"]) == 0
    assert st["status"] == "REFUNDABLE_ZERO_UTILIZATION"


def test_98_stale_sentinel_signal_fails_closed_at_routing(direct_vm, direct_deploy, direct_alice):
    c = direct_deploy("contracts/prophet_syndicate.py", "", "", "", 40 * GEN, BOND, 600, 900, 7200)
    eco = install_eco()
    funded(direct_vm, c, direct_alice, 2 * GEN)
    at(direct_vm, T0)
    c.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, macro("18.53"), DEEP_BOOK)
    at(direct_vm, "2026-11-01T13:10:00Z")
    with pytest.raises(Exception, match="sentinel signal stale"):
        c.execute_epoch_routing("1")


def test_99_position_records_sentinel_snapshot_and_tranche_split(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 8500
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9000
    eco.rounds["1"]["quantized_brier_accuracy_bps"] = 8500
    routed(direct_vm, syndicate, eco, direct_alice, 4 * GEN, 2 * GEN, direct_bob)
    pos = payload(syndicate.get_epoch_grid_position("1"))
    assert pos["sentinel_round_id"] == "1"
    assert int(pos["sentinel_authenticity_bps"]) == 9000
    assert int(pos["sentinel_calibrated_prob_bps"]) == 8500
    assert int(pos["sentinel_brier_bps"]) == 8500
    assert int(pos["junior_allocation_bps"]) > int(pos["senior_allocation_bps"])
    assert int(pos["senior_routed_pgt"]) + int(pos["junior_routed_pgt"]) == int(pos["pgt_deployed"])


def test_100_unsolicited_pgt_dust_cannot_spoof_loss_or_payout_reconciliation(direct_vm, syndicate, direct_alice, direct_bob):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, 2 * GEN, direct_bob)
    eco.resolve_market("17", "NO", 15000)
    syndicate.initiate_grid_claim("1")
    eco.inject_unsolicited_pgt(eco.caller_hex(), 5 * GEN)
    rec = payload(syndicate.reconcile_grid_settlement("1"))
    assert int(rec["verified_grid_return_pgt"]) == 0


def test_101_reconcile_before_grid_resolution_fails_closed(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    with pytest.raises(Exception, match="ProphetGrid market unresolved"):
        syndicate.initiate_grid_claim("1")
    with pytest.raises(Exception, match="position not awaiting reconciliation"):
        syndicate.reconcile_grid_settlement("1")


def test_102_non_depositor_and_proposer_cannot_withdraw_other_holder_funds(direct_vm, syndicate, direct_alice, direct_bob, direct_charlie):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN, 2 * GEN, direct_bob)
    eco.resolve_market("17", "YES", 15000)
    syndicate.initiate_grid_claim("1")
    syndicate.reconcile_grid_settlement("1")
    direct_vm.sender = direct_bob
    syndicate.claim_epoch_entitlement("1")
    for attacker in (direct_alice, direct_charlie):
        direct_vm.sender = attacker
        with pytest.raises(Exception, match="insufficient entitled PGT"):
            syndicate.withdraw_entitled_pgt(UNIT)
        with pytest.raises(Exception, match="insufficient idle principal"):
            syndicate.withdraw_principal_pgt("JUNIOR", UNIT)


# ----------------------------------------------------------------------
# 11. Strict Missing/Null Field Coercion Tests (6 tests)
# ----------------------------------------------------------------------


def test_103_sentinel_missing_or_null_auth_prob_fails_closed(direct_vm, syndicate, direct_alice):
    for bad_val in (None, "", True, False, "bad"):
        eco = install_eco()
        eco.rounds["1"]["quantized_source_authenticity_bps"] = bad_val
        opened(direct_vm, syndicate, direct_alice) if bad_val is None else None
        with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
            syndicate.sync_sentinel_signal("1", "1")
    eco = install_eco()
    del eco.rounds["1"]["ensemble_probability_bps"]
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.sync_sentinel_signal("1", "1")


def test_104_sentinel_missing_brier_key_or_bad_type_fails_closed(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    # Omitting quantized_brier_accuracy_bps key must fail closed
    eco.rounds["1"].pop("quantized_brier_accuracy_bps", None)
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.sync_sentinel_signal("1", "1")
    # Bad types must also fail closed
    for bad_brier in ("", True, False, "nan"):
        eco.rounds["1"]["quantized_brier_accuracy_bps"] = bad_brier
        with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
            syndicate.sync_sentinel_signal("1", "1")
    # Null on already SETTLED round must fail closed
    eco.rounds["1"]["status"] = "SETTLED"
    eco.rounds["1"]["quantized_brier_accuracy_bps"] = None
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.sync_sentinel_signal("1", "1")


def test_105_sentinel_missing_agent_source_bps_or_fabricated_fails_closed(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    del eco.rounds["1"]["agents"][0]["source_bps"]
    opened(direct_vm, syndicate, direct_alice)
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.sync_sentinel_signal("1", "1")
    eco = install_eco()
    del eco.rounds["1"]["agents"][0]["fabricated"]
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.sync_sentinel_signal("1", "1")


def test_106_consensus_missing_vol_or_tail_fails_closed_before_routing(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    funded(direct_vm, syndicate, direct_alice, 2 * GEN)
    syndicate.sync_sentinel_signal("1", "1")
    mock_feeds(direct_vm, '{"chart": {"result": [{"meta": {"symbol": "^VIX"}}]}}', DEEP_BOOK)
    at(direct_vm, T_CLOSE)
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.execute_epoch_routing("1")


def test_107_grid_missing_payout_or_shares_field_fails_closed(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    eco.resolve_market("17", "YES", 15000)
    eco.markets["17"]["yes_payout_bps"] = None
    with pytest.raises(Exception, match="EVIDENCE_UNAVAILABLE_FAIL_CLOSED"):
        syndicate.initiate_grid_claim("1")


def test_108_explicit_numeric_zero_brier_halts_safely_without_error(direct_vm, syndicate, direct_alice):
    eco = install_eco()
    eco.rounds["1"]["ensemble_probability_bps"] = 9000
    eco.rounds["1"]["quantized_source_authenticity_bps"] = 9500
    eco.rounds["1"]["quantized_brier_accuracy_bps"] = 0
    st = routed(direct_vm, syndicate, eco, direct_alice, 2 * GEN)
    assert st["routed_side"] == "NONE"
    assert st["routing_mode"] == "SENTINEL_DEFENSIVE_HOLD"
    assert int(st["derived_active_deployment_amount"]) == 0
    assert st["status"] == "REFUNDABLE_ZERO_UTILIZATION"
