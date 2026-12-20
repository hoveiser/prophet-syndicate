"""Shared fixtures and ecosystem mock helpers for ProphetSyndicate Milestone v2 direct tests."""

import json
import os
import sys
import tempfile

import pytest

CONTRACT = "contracts/prophet_syndicate.py"


def _patch_gltest_fd0_for_windows():
    """Keep gltest fd0 injection Windows-safe without breaking calldata encoding."""
    try:
        from gltest.direct import loader as gl_loader
    except Exception:
        return
    if getattr(gl_loader, "_fd0_windows_patched", False):
        return

    def _inject_message_to_fd0(vm):
        from genlayer.py import calldata
        from genlayer.py.types import Address

        sender_addr = vm.sender
        if isinstance(sender_addr, bytes):
            sender_addr = Address(sender_addr)
        contract_addr = vm._contract_address
        if isinstance(contract_addr, bytes):
            contract_addr = Address(contract_addr)
        origin_addr = vm.origin
        if isinstance(origin_addr, bytes):
            origin_addr = Address(origin_addr)
        message_data = {
            "contract_address": contract_addr,
            "sender_address": sender_addr,
            "origin_address": origin_addr,
            "stack": [],
            "value": vm._value,
            "datetime": vm._datetime,
            "is_init": False,
            "chain_id": vm._chain_id,
            "entry_kind": 0,
            "entry_data": b"",
            "entry_stage_data": None,
        }
        encoded = calldata.encode(message_data)
        fd, path = tempfile.mkstemp()
        try:
            os.write(fd, encoded)
            os.lseek(fd, 0, os.SEEK_SET)
            vm._original_stdin_fd = os.dup(0)
            os.dup2(fd, 0)
        finally:
            os.close(fd)
            try:
                os.unlink(path)
            except OSError:
                pass

    gl_loader._inject_message_to_fd0 = _inject_message_to_fd0
    gl_loader._fd0_windows_patched = True


_patch_gltest_fd0_for_windows()

GEN = 10 ** 18
UNIT = 10 ** 15
BOND = 10 ** 16
DEEP = 10 ** 6
SHALLOW = 10 ** 9
DEF_GRID = "0x31c53838ff49168128d772625e34d3d2f7e11116"
DEF_SENT = "0x3bd364d41fca43c4a3d533ecb445c58316cf4e17"

MACRO_JSON = json.dumps({"chart": {"result": [{"meta": {"symbol": "^VIX", "regularMarketPrice": 18.53}}]}})
DEPTH_JSON = json.dumps(
    {
        "markets": [
            {"total_pot": 1000000, "yes_pool": 750000, "no_pool": 250000},
            {"total_pot": 600000, "yes_pool": 450000, "no_pool": 150000},
        ],
        "platform_stats": {"total_volume": 2800000},
    }
)


def _norm_addr(v) -> str:
    if isinstance(v, bytes):
        return "0x" + v.hex()
    if hasattr(v, "as_bytes"):
        return "0x" + bytes(v.as_bytes).hex()
    return str(v).strip().lower()


class MockEcosystem:
    """In-memory twin of ProphetSentinel v2, ProphetGrid v1, and EVM EOA recipients."""

    def __init__(self, grid_addr=DEF_GRID, sent_addr=DEF_SENT):
        self.grid_addr = _norm_addr(grid_addr)
        self.sent_addr = _norm_addr(sent_addr)
        self.eoa_fail = False
        self.emitted_calls = []
        self.rounds = {
            "1": {
                "round_id": "1",
                "market_id": "17",
                "status": "AUDITED",
                "quantized_source_authenticity_bps": 10000,
                "ensemble_probability_bps": 8000,
                "quantized_brier_accuracy_bps": None,
                "agents": [
                    {"address": "0x" + "1" * 40, "fabricated": False, "source_bps": 10000, "probability_bps": 8000}
                ],
            }
        }
        self.token_balances = {}
        self.markets = {
            "17": {
                "market_id": "17",
                "status": "OPEN",
                "mode": "",
                "yes_payout_bps": 0,
                "no_payout_bps": 0,
                "pot": 0,
                "yes_budget": 0,
                "no_budget": 0,
                "can_trade": True,
                "can_claim": False,
                "can_refund": False,
                "refundable": False,
                "payout_multiplier_bps": 15000,
            }
        }
        self.shares = {}  # (mid, acct) -> {"YES": int, "NO": int}

    def caller_hex(self) -> str:
        gl = sys.modules["genlayer.gl"]
        return _norm_addr(gl.message.contract_address)

    def inject_unsolicited_pgt(self, target_hex: str, amount: int) -> None:
        t = _norm_addr(target_hex)
        self.token_balances[t] = self.token_balances.get(t, 0) + amount

    def resolve_market(self, market_id: str, winning_side: str, payout_multiplier_bps: int = 15000) -> None:
        m = self.markets[str(market_id)]
        m["status"] = "FINALIZED"
        m["mode"] = "PAYOUT"
        m["can_trade"] = False
        m["can_claim"] = True
        m["can_refund"] = False
        m["yes_payout_bps"] = 10000 if winning_side == "YES" else 0
        m["no_payout_bps"] = 10000 if winning_side == "NO" else 0
        m["payout_multiplier_bps"] = payout_multiplier_bps
        pot = m["pot"]
        payout = max(pot, pot * payout_multiplier_bps // 10000)
        m["pot"] = payout
        m["yes_budget"] = payout if winning_side == "YES" else 0
        m["no_budget"] = payout if winning_side == "NO" else 0

    def refund_market(self, market_id: str) -> None:
        m = self.markets[str(market_id)]
        m["status"] = "FINALIZED"
        m["mode"] = "REFUNDABLE_ZERO_WINNERS"
        m["can_trade"] = False
        m["can_claim"] = False
        m["can_refund"] = True
        m["refundable"] = True

    def proxy(self, address):
        addr = _norm_addr(address)
        if addr == self.sent_addr:
            return _SentinelProxy(self)
        if addr == self.grid_addr:
            return _GridProxy(self)
        return _EoaProxy(self, addr)


class _EoaProxy:
    def __init__(self, eco: MockEcosystem, addr: str):
        self.eco = eco
        self.addr = addr

    def emit_transfer(self, *args, **kwargs):
        if self.eco.eoa_fail:
            raise RuntimeError("EOA transfer failed")
        self.eco.emitted_calls.append(("EOA_TRANSFER", self.addr, int(kwargs.get("value", 0) or 0)))


class _SentinelProxy:
    def __init__(self, eco: MockEcosystem):
        self.eco = eco

    def view(self):
        return self

    def get_round(self, round_id: str):
        rk = str(round_id)
        if rk not in self.eco.rounds:
            raise RuntimeError("Unknown round")
        return self.eco.rounds[rk]


class _GridProxy:
    def __init__(self, eco: MockEcosystem):
        self.eco = eco

    def view(self):
        return _GridView(self.eco)

    def emit(self, *args, **kwargs):
        return _GridWrite(self.eco, int(kwargs.get("value", 0) or 0))


class _GridView:
    def __init__(self, eco: MockEcosystem):
        self.eco = eco

    def get_market(self, market_id: str) -> str:
        return json.dumps(self.eco.markets[str(market_id)])

    def token_balance_of(self, account: str) -> int:
        return self.eco.token_balances.get(_norm_addr(account), 0)

    def preview_payout(self, market_id: str, account: str) -> str:
        mid, acct = str(market_id), _norm_addr(account)
        sh = self.eco.shares.get((mid, acct), {"YES": 0, "NO": 0})
        m = self.eco.markets[mid]
        est = 0
        if m["status"] == "FINALIZED" and m["mode"] == "PAYOUT":
            if (m.get("yes_payout_bps") or 0) > 0 and sh["YES"] > 0:
                est += max(sh["YES"], sh["YES"] * m.get("payout_multiplier_bps", 10000) // 10000)
            if (m.get("no_payout_bps") or 0) > 0 and sh["NO"] > 0:
                est += max(sh["NO"], sh["NO"] * m.get("payout_multiplier_bps", 10000) // 10000)
        return json.dumps(
            {
                "market_id": mid,
                "yes_shares": sh["YES"],
                "no_shares": sh["NO"],
                "principal": sh["YES"] + sh["NO"],
                "estimated_payout": est,
                "refund_amount": (sh["YES"] + sh["NO"]) if m["can_refund"] else 0,
                "status": m["status"],
                "can_claim": m["can_claim"] and est > 0,
            }
        )


class _GridWrite:
    def __init__(self, eco: MockEcosystem, value: int):
        self.eco = eco
        self.value = value

    def fund_pgt_vault_payable(self):
        c = self.eco.caller_hex()
        self.eco.token_balances[c] = self.eco.token_balances.get(c, 0) + self.value
        self.eco.emitted_calls.append(("fund_pgt_vault_payable", c, self.value))

    def buy_outcome_shares(self, market_id: str, side: str, amount: int):
        c = self.eco.caller_hex()
        amt = int(amount)
        assert self.eco.token_balances.get(c, 0) >= amt, "insufficient PGT balance"
        self.eco.token_balances[c] -= amt
        sh = self.eco.shares.setdefault((str(market_id), c), {"YES": 0, "NO": 0})
        sh[side] += amt
        self.eco.markets[str(market_id)]["pot"] += amt
        self.eco.emitted_calls.append(("buy_outcome_shares", market_id, side, amt))

    def claim_market_winnings(self, market_id: str):
        c = self.eco.caller_hex()
        mid = str(market_id)
        pv = json.loads(_GridView(self.eco).preview_payout(mid, c))
        payout = int(pv["estimated_payout"])
        assert payout > 0, "no winning shares"
        self.eco.shares[(mid, c)] = {"YES": 0, "NO": 0}
        self.eco.token_balances[c] = self.eco.token_balances.get(c, 0) + payout
        self.eco.emitted_calls.append(("claim_market_winnings", mid, payout))

    def claim_refund(self, market_id: str):
        c = self.eco.caller_hex()
        mid = str(market_id)
        sh = self.eco.shares.get((mid, c), {"YES": 0, "NO": 0})
        amt = sh["YES"] + sh["NO"]
        assert amt > 0, "no refund shares"
        self.eco.shares[(mid, c)] = {"YES": 0, "NO": 0}
        self.eco.token_balances[c] = self.eco.token_balances.get(c, 0) + amt
        self.eco.emitted_calls.append(("claim_refund", mid, amt))

    def transfer_tokens(self, to: str, amount: int):
        c = self.eco.caller_hex()
        t = _norm_addr(to)
        amt = int(amount)
        assert self.eco.token_balances.get(c, 0) >= amt, "insufficient PGT transfer"
        self.eco.token_balances[c] -= amt
        self.eco.token_balances[t] = self.eco.token_balances.get(t, 0) + amt
        self.eco.emitted_calls.append(("transfer_tokens", t, amt))


def install_eco(eco=None) -> MockEcosystem:
    eco = eco or MockEcosystem()
    gl = sys.modules["genlayer.gl"]
    gl.get_contract_at = lambda address: eco.proxy(address)
    return eco


def deploy(direct_deploy):
    return direct_deploy(
        CONTRACT,
        "",
        "",
        "",
        40 * GEN,
        BOND,
        600,
        900,
        1800,
        "",
    )


def at(direct_vm, timestamp: str) -> None:
    gl = sys.modules.get("genlayer.gl")
    assert gl is not None
    gl.message_raw["datetime"] = timestamp


def mock_feeds(direct_vm, macro=MACRO_JSON, depth=DEPTH_JSON) -> None:
    direct_vm.mock_web(r"query1\.finance\.yahoo\.com", {"status": 200, "body": macro})
    direct_vm.mock_web(r"raw\.githubusercontent\.com.*prophet-grid.*", {"status": 200, "body": depth})


def payload(value) -> dict:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if isinstance(value, str):
        return json.loads(value)
    return value


@pytest.fixture
def eco(syndicate):
    return install_eco()


@pytest.fixture
def syndicate(direct_deploy):
    c = deploy(direct_deploy)
    install_eco()
    return c


@pytest.fixture
def clock():
    return {
        "open": "2026-11-01T12:00:00Z",
        "closed": "2026-11-01T12:10:01Z",
        "audited": "2026-11-01T12:11:00Z",
        "challenge_open": "2026-11-01T12:20:00Z",
        "settle": "2026-11-01T12:30:01Z",
        "timed_out": "2026-11-01T12:50:01Z",
    }


def state_for(contract, epoch_id) -> dict:
    rows = payload(contract.get_custody_accounting_summary())["epochs"]
    for row in rows:
        if row["epoch_id"] == str(int(epoch_id)):
            return row
    raise AssertionError("epoch %s missing" % epoch_id)


def split_receipt(value) -> list:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return str(value).split(":")
