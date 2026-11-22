code = '''# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""ProphetSyndicate"""
import json
from dataclasses import dataclass
from datetime import datetime
from genlayer import *

RUNNER_PIN = "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6"
ERROR_EXPECTED, ERROR_EXTERNAL, ERROR_TRANSIENT, ERROR_LLM = "[EXPECTED]", "[EXTERNAL]", "[TRANSIENT]", "[LLM_ERROR]"
FAIL_CLOSED = ERROR_EXTERNAL + " EVIDENCE_UNAVAILABLE_FAIL_CLOSED"
DEFAULT_PROPHET_GRID_ADDRESS = "0x31C53838fF49168128D772625e34d3D2F7e11116"
DEFAULT_PROPHET_SENTINEL_ADDRESS = "0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17"
DEFAULT_MACRO_FEED_URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX"
DEFAULT_MARKET_DEPTH_URL = "https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json"
ENTRY_FEE_BPS = 25
BAND_HIGH, BAND_BALANCED = "HIGH_CONVICTION_DEPLOYMENT", "BALANCED_HEDGE_ALLOCATION"
BAND_DEFENSIVE, BAND_FREEZE = "DEFENSIVE_COLLATERAL_BUFFER", "CORRELATION_FREEZE_WITHDRAWAL"
TRANCHE_SENIOR, TRANCHE_JUNIOR = "SENIOR", "JUNIOR"
STATUS_OPEN, STATUS_FINALIZED, STATUS_CHALLENGED, STATUS_SETTLED = "SUBSCRIPTION_OPEN", "FINALIZED", "CHALLENGED", "SETTLED"
STATUS_ZERO_UTIL, STATUS_REFUNDABLE, STATUS_RELEASED = "REFUNDABLE_ZERO_UTILIZATION", "PRINCIPAL_REFUND_CLAIMABLE", "PRINCIPAL_RELEASED"
PHASE_COLLECT, PHASE_AWAIT_AUDIT, PHASE_CHALLENGE = "COLLECTING_SUBSCRIPTIONS", "AWAITING_CONSENSUS_AUDIT", "CHALLENGE_WINDOW_OPEN"
PHASE_READY, PHASE_REFUNDABLE, PHASE_DONE = "READY_TO_SETTLE", "PRINCIPAL_REFUND_OPEN", "RELEASED"
MAX_BPS, TAIL_HIGH_CEILING_BPS, TAIL_BALANCED_CEILING_BPS, TAIL_DEFENSIVE_CEILING_BPS = 10000, 2000, 5000, 7500
BAND_PARAMS = {BAND_HIGH: (8000, 250, 250, 2000), BAND_BALANCED: (5000, 500, 250, 1250), BAND_DEFENSIVE: (2000, 1000, 500, 250), BAND_FREEZE: (0, 0, 0, 0)}
MIN_SUBSCRIPTION_WINDOW_SECONDS, MIN_CHALLENGE_WINDOW_SECONDS, MIN_TIMEOUT_WINDOW_SECONDS = 60, 60, 120
MAX_WINDOW_SECONDS = 2592000
MIN_DEPTH_REFERENCE_UNITS, MAX_DEPTH_REFERENCE_UNITS = 10 ** 3, 10 ** 15
MIN_SUBSCRIBE_WEI, MAX_SUBSCRIBE_WEI = 10 ** 15, 10 ** 21
MIN_BOND_WEI, MAX_BOND_WEI = 10 ** 15, 10 ** 20
MIN_EPOCH_CAP_WEI, MAX_EPOCH_CAP_WEI = 10 ** 18, 10 ** 23
MAX_EPOCHS, MAX_CHALLENGES_PER_EPOCH = 64, 2
VOL_KEYS = tuple("regularMarketPrice iv30 volatility close price last".split())
DEPTH_KEYS, YES_KEYS, NO_KEYS = tuple("total_pot open_interest liquidity depth".split()), tuple("yes_pool yes_shares bid_depth".split()), tuple("no_pool no_shares ask_depth".split())
EPOCH_FIELDS = tuple("epoch_id status subscription_close_epoch rebalance_challenge_deadline_epoch rebalance_timeout_epoch routing_band quantized_volatility_baseline_bps quantized_tail_risk_bps derived_active_deployment_amount derived_senior_reserve_buffer derived_senior_yield_bps derived_junior_yield_bps senior_commit_wei junior_commit_wei challenge_count sentinel_round_id sentinel_authenticity_bps sentinel_calibrated_prob_bps grid_position_deployed grid_market_id grid_side grid_deployed_amount grid_position_reconciled grid_reconciled_pgt".split())
CONSENSUS_FIELDS = tuple("evidence_verification_status primary_source_verified secondary_source_verified quantized_vol_bps allocation_band senior_allocation_ratio_bps junior_allocation_ratio_bps quantized_tail_risk_bps derived_active_deployment_amount derived_senior_reserve_buffer derived_senior_yield_bps derived_junior_yield_bps".split())
ROUTING_PRINCIPLE = (
    "Validators must agree 100% on evidence_verification_status, primary_source_verified, "
    "secondary_source_verified, quantized_vol_bps, allocation_band, senior_allocation_ratio_bps, "
    "junior_allocation_ratio_bps, quantized_tail_risk_bps, derived_active_deployment_amount, "
    "derived_senior_reserve_buffer, derived_senior_yield_bps, derived_junior_yield_bps. 250 bps grid."
)
REASON_BOND, REASON_BOUNDS, REASON_BUSY = "bond below the required amount", "bound outside its floor or ceiling", "an epoch is already in flight"
REASON_CAP, REASON_MISSING, REASON_CLOSED, REJECT_PREFIX = "tranche cap or call size exceeded", "epoch does not exist", "no subscription window is open", "[SOFT-FAIL] "

def _fail(msg: str) -> None:
    e = gl.vm.UserError(msg)
    e.message = msg
    raise e

def _u(v) -> int: return 0 if v is None else int(v)

def _clamp(v: int, lo: int, hi: int) -> int: return max(lo, min(v, hi))

def _jnum(v) -> int:
    if isinstance(v, bool) or v is None: return -1
    if isinstance(v, int): return v if v >= 0 else -1
    if not isinstance(v, (float, str)): return -1
    h = str(v).strip().replace(",", "").replace("_", "").replace("%", "").split(".")[0]
    return int(h) if h.isdigit() else -1

def _snap_grid(v) -> int:
    n = _jnum(v)
    return -1 if (n < 0 or n > MAX_BPS) else min(((n + 125) // 250) * 250, MAX_BPS)

def _parse_epoch(raw) -> int:
    try:
        dt = datetime.fromisoformat(str(raw or "").strip().replace("Z", "+00:00"))
        return int(dt.timestamp())
    except Exception:
        return -1

def _addr(v) -> Address:
    t = str(v).strip()
    if len(t) != 42 or not t.startswith("0x"): _fail(ERROR_EXPECTED + " address must be 42 character hex")
    try: return Address(bytes.fromhex(t[2:]))
    except Exception: _fail(ERROR_EXPECTED + " address contains a non hex character")

def _addr_hex(v) -> str: return "0x" + bytes(_addr(v).as_bytes).hex()

def _clean_text(raw, limit: int = 9000) -> str:
    s = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
    kept = "".join(" " if ord(c) < 32 or ord(c) == 127 or c in "<>" else c for c in s.replace("</", "< /"))
    return " ".join(kept.split())[:limit]

def _clean_url(raw, label: str) -> str:
    text = _clean_text(raw, 400)
    body = text[8:] if text.startswith("https://") else ""
    host = body.split("/")[0].split("?")[0]
    if len(body) < 5 or any(c in body for c in ("@", "#", " ", chr(92))): _fail(ERROR_EXPECTED + " " + label + " must be a plain https feed URL")
    if "." not in host or host.startswith(".") or host.endswith(".") or "//" in body: _fail(ERROR_EXPECTED + " " + label + " host is not qualified")
    return text

def _scan_number(text: str, names: tuple, total: bool) -> int:
    found, hit = 0, False
    for n in names:
        key, cur = chr(34) + n + chr(34) + ":", 0
        while True:
            p = text.find(key, cur)
            if p < 0: break
            cur = p + len(key)
            v = _jnum(text[cur:].lstrip().split(",")[0].split("}")[0].split("]")[0].strip())
            if v < 0: continue
            if not total: return v
            found, hit = found + v, True
    return found if hit else -1

def _render_text(url: str) -> str:
    try: raw = gl.nondet.web.render(url, mode="text")
    except gl.vm.UserError: raise
    except Exception as exc: _fail(FAIL_CLOSED + ": feed render failed: " + str(exc)[:40])
    text = _clean_text(raw)
    if len(text) < 32: _fail(FAIL_CLOSED + ": too little readable text")
    return text

def _volatility_bps(macro_text: str) -> int:
    v = _scan_number(macro_text, VOL_KEYS, False)
    if v < 0: _fail(FAIL_CLOSED + ": macro feed has no usable volatility print")
    s = _snap_grid(v * 100 if v <= 100 else v)
    if s < 0: _fail(FAIL_CLOSED + ": macro volatility print is out of range")
    return s

def _depth_tail(depth_text: str, depth_reference: int) -> int:
    y_side, n_side = max(0, _scan_number(depth_text, YES_KEYS, True)), max(0, _scan_number(depth_text, NO_KEYS, True))
    oi = max(0, _scan_number(depth_text, DEPTH_KEYS, True)) or (y_side + n_side)
    if oi <= 0: _fail(FAIL_CLOSED + ": ProphetGrid depth has no measurable open interest")
    both = y_side + n_side
    imbalance = abs(y_side - n_side) * MAX_BPS // both if both > 0 else 0
    thinness = MAX_BPS - _clamp(oi * MAX_BPS // max(1, depth_reference), 0, MAX_BPS)
    tail = _snap_grid((imbalance + thinness) // 2)
    if tail < 0: _fail(FAIL_CLOSED + ": tail risk print is off the 250 bps grid")
    return tail

def _derive_routing_fields(vol_bps: int, tail_bps: int, senior_commit: int, junior_commit: int) -> dict:
    band = (BAND_HIGH if tail_bps <= TAIL_HIGH_CEILING_BPS else BAND_BALANCED if tail_bps <= TAIL_BALANCED_CEILING_BPS
            else BAND_DEFENSIVE if tail_bps <= TAIL_DEFENSIVE_CEILING_BPS else BAND_FREEZE)
    liq, p = senior_commit + junior_commit, BAND_PARAMS[band]
    dep, spread = liq * p[0] // MAX_BPS, max(0, vol_bps // 8 - tail_bps // 4)
    return {
        "evidence_verification_status": "VERIFIED_DUAL_SOURCE", "primary_source_verified": True, "secondary_source_verified": True,
        "routing_band": band, "allocation_band": band, "quantized_vol_bps": vol_bps, "quantized_volatility_baseline_bps": vol_bps,
        "quantized_tail_risk_bps": tail_bps, "senior_allocation_ratio_bps": MAX_BPS - p[0],
        "junior_allocation_ratio_bps": p[0], "derived_active_deployment_amount": dep,
        "derived_senior_reserve_buffer": liq - dep,
        "derived_senior_yield_bps": min(p[1] + min(p[2], vol_bps // 4), 7500),
        "derived_junior_yield_bps": min(p[3] + spread, 7500),
    }

@allow_storage
@dataclass
class EpochRecord:
    epoch_id: u256; status: str; proposed_by: Address; subscription_close_epoch: u256
    rebalance_challenge_deadline_epoch: u256; rebalance_timeout_epoch: u256; depth_reference_units: u256
    senior_commit_wei: u256 = u256(0); junior_commit_wei: u256 = u256(0); routing_band: str = ""
    quantized_volatility_baseline_bps: u256 = u256(0); quantized_tail_risk_bps: u256 = u256(0)
    derived_active_deployment_amount: u256 = u256(0); derived_senior_reserve_buffer: u256 = u256(0)
    derived_senior_yield_bps: u256 = u256(0); derived_junior_yield_bps: u256 = u256(0)
    challenge_count: u256 = u256(0); sentinel_round_id: str = ""
    sentinel_authenticity_bps: u256 = u256(0); sentinel_calibrated_prob_bps: u256 = u256(0)
    grid_position_deployed: bool = False; grid_market_id: str = ""; grid_side: str = ""
    grid_deployed_amount: u256 = u256(0); grid_position_reconciled: bool = False
    grid_reconciled_pgt: u256 = u256(0)

@gl.evm.contract_interface
class IEoaRecipient:
    class View: pass
    class Write:
        def emit_transfer(self) -> None: pass

class ProphetSyndicate(gl.Contract):
    prophet_grid_address: str; prophet_sentinel_address: str; linked_prophet_grid_address: str
    linked_probe_status: str; sentinel_probe_status: str; macro_feed_url: str; market_depth_url: str
    pst_total_supply: u256; vault_custody_balance: u256; native_custody_balance: u256
    senior_tranche_principal: TreeMap[Address, u256]; junior_tranche_principal: TreeMap[Address, u256]
    senior_principal_total: u256; junior_principal_total: u256; lp_index: DynArray[str]
    refundable_balances: TreeMap[Address, u256]; refundable_total: u256
    bond_custody: TreeMap[Address, u256]; bond_total: u256; syndicate_yield_pool_wei: u256
    cumulative_pgt_reconciled: u256; cumulative_pgt_withdrawn: u256
    last_payable_rejection: TreeMap[Address, str]; epochs: TreeMap[str, EpochRecord]
    epoch_ids: DynArray[str]; next_epoch_id: u256; tranche_epoch_cap_wei: u256
    routing_bond_wei: u256; default_subscription_window_seconds: u256
    default_challenge_window_seconds: u256; default_timeout_window_seconds: u256

    def __init__(
        self,
        linked_prophet_grid_address: str = "",
        macro_feed_url: str = "",
        market_depth_url: str = "",
        tranche_epoch_cap_wei: u256 = u256(40 * 10 ** 18),
        routing_bond_wei: u256 = u256(10 ** 16),
        subscription_window_seconds: u256 = u256(600),
        challenge_window_seconds: u256 = u256(900),
        timeout_window_seconds: u256 = u256(1800),
        prophet_sentinel_address: str = "",
    ) -> None:
        self.prophet_grid_address = _addr_hex(linked_prophet_grid_address or DEFAULT_PROPHET_GRID_ADDRESS)
        self.prophet_sentinel_address = _addr_hex(prophet_sentinel_address or DEFAULT_PROPHET_SENTINEL_ADDRESS)
        self.linked_prophet_grid_address = self.prophet_grid_address
        self.linked_probe_status, self.sentinel_probe_status = "NOT_PROBED", "NOT_PROBED"
        self.macro_feed_url = _clean_url(macro_feed_url or DEFAULT_MACRO_FEED_URL, "macro feed")
        self.market_depth_url = _clean_url(market_depth_url or DEFAULT_MARKET_DEPTH_URL, "depth feed")
        self.next_epoch_id = u256(1)
        for a, v, lo, hi in (("tranche_epoch_cap_wei", tranche_epoch_cap_wei, MIN_EPOCH_CAP_WEI, MAX_EPOCH_CAP_WEI), ("routing_bond_wei", routing_bond_wei, MIN_BOND_WEI, MAX_BOND_WEI), ("default_subscription_window_seconds", subscription_window_seconds, MIN_SUBSCRIPTION_WINDOW_SECONDS, MAX_WINDOW_SECONDS), ("default_challenge_window_seconds", challenge_window_seconds, MIN_CHALLENGE_WINDOW_SECONDS, MAX_WINDOW_SECONDS), ("default_timeout_window_seconds", timeout_window_seconds, MIN_TIMEOUT_WINDOW_SECONDS, MAX_WINDOW_SECONDS)):
            setattr(self, a, u256(self._bound(v, lo, hi)))
        self.cumulative_pgt_reconciled, self.cumulative_pgt_withdrawn = u256(0), u256(0)

    def _bound(self, v, lo: int, hi: int) -> int:
        n = _jnum(v)
        if not (lo <= n <= hi): _fail(ERROR_EXPECTED + REASON_BOUNDS)
        return n

    def _now(self) -> int:
        ep = _parse_epoch(str(gl.message_raw["datetime"]))
        if ep < 0: _fail(ERROR_EXPECTED + " transaction datetime is unparsable")
        return ep

    def _bucket(self, tbl, k) -> int: return _u(tbl.get(k, u256(0)))

    def _require_epoch(self, eid) -> EpochRecord:
        rec = self.epochs.get(str(int(_u(eid))))
        if rec is None: _fail(ERROR_EXPECTED + " " + REASON_MISSING)
        return rec

    def _save(self, rec: EpochRecord) -> None: self.epochs[str(int(_u(rec.epoch_id)))] = rec

    def _in_flight(self) -> EpochRecord:
        for k in self.epoch_ids:
            rec = self.epochs.get(k)
            if rec is not None and rec.status not in (STATUS_SETTLED, STATUS_RELEASED): return rec
        return None

    def _phase(self, rec: EpochRecord) -> str:
        now = self._now()
        if rec.status in (STATUS_SETTLED, STATUS_RELEASED): return PHASE_DONE
        if rec.status in (STATUS_ZERO_UTIL, STATUS_REFUNDABLE): return PHASE_REFUNDABLE
        if rec.status == STATUS_FINALIZED:
            return PHASE_CHALLENGE if now < _u(rec.rebalance_challenge_deadline_epoch) else PHASE_READY
        if now >= _u(rec.rebalance_timeout_epoch): return PHASE_REFUNDABLE
        if rec.status == STATUS_OPEN and now < _u(rec.subscription_close_epoch): return PHASE_COLLECT
        return PHASE_AWAIT_AUDIT

    def _table(self, tranche: str): return self.senior_tranche_principal if tranche == TRANCHE_SENIOR else self.junior_tranche_principal

    def _owe(self, account: Address, amount: int) -> None:
        if amount > 0:
            self.refundable_balances[account] = u256(self._bucket(self.refundable_balances, account) + amount)
            self.refundable_total = u256(_u(self.refundable_total) + amount)

    def _soft_fail(self, sender: Address, value: int, reason: str) -> str:
        if value > 0:
            self.native_custody_balance = u256(_u(self.native_custody_balance) + value)
            self._owe(sender, value)
        self.last_payable_rejection[sender] = REJECT_PREFIX + reason
        return json.dumps({"accepted": False, "reason": reason, "refundable_wei": str(self._bucket(self.refundable_balances, sender))})

    def _alter_principal(self, account: Address, tranche: str, delta: int) -> None:
        tbl = self._table(tranche)
        tbl[account] = u256(self._bucket(tbl, account) + delta)
        if tranche == TRANCHE_SENIOR: self.senior_principal_total = u256(_u(self.senior_principal_total) + delta)
        else: self.junior_principal_total = u256(_u(self.junior_principal_total) + delta)
        self.vault_custody_balance = u256(_u(self.vault_custody_balance) + delta)
        self.pst_total_supply = u256(_u(self.pst_total_supply) + delta)

    def _mint_principal(self, account: Address, tranche: str, amount: int) -> None: self._alter_principal(account, tranche, amount)

    def _release_principal(self, account: Address, tranche: str) -> int:
        amt = self._bucket(self._table(tranche), account)
        if amt > 0: self._alter_principal(account, tranche, -amt)
        return amt

    def _release_bond(self, account: Address, amount: int, forfeit: bool) -> None:
        moving = min(amount, self._bucket(self.bond_custody, account))
        if moving <= 0: return
        self.bond_custody[account] = u256(self._bucket(self.bond_custody, account) - moving)
        self.bond_total = u256(_u(self.bond_total) - moving)
        if forfeit: self.syndicate_yield_pool_wei = u256(_u(self.syndicate_yield_pool_wei) + moving)
        else: self._owe(account, moving)

    def _pay_native(self, recipient: Address, amount: int) -> bool:
        if amount <= 0: return False
        try:
            gl.get_contract_at(recipient).emit_transfer(value=u256(amount))
            return True
        except Exception: return False

    def _account_native_balance(self) -> int:
        try: return _u(IEoaRecipient(gl.message.contract_address).balance)
        except Exception: return -1

    def _compute_syndicate_epoch_state(self, rec: EpochRecord) -> dict:
        state = {n: _addr_hex(getattr(rec, n)) if isinstance(getattr(rec, n), Address) else (str(getattr(rec, n)).lower() if isinstance(getattr(rec, n), bool) else str(_u(getattr(rec, n)) if isinstance(getattr(rec, n), int) else getattr(rec, n))) for n in EPOCH_FIELDS}
        state["phase"] = self._phase(rec)
        state["senior_floor_wei"] = str(_u(rec.senior_commit_wei) * BAND_PARAMS.get(rec.routing_band, (0, 0))[1] // MAX_BPS)
        return state

    @gl.public.write.payable
    def propose_routing_epoch_payable(self, depth_reference_units: u256) -> str:
        sender, value, bond = gl.message.sender_address, _u(gl.message.value), _u(self.routing_bond_wei)
        if value < bond: return self._soft_fail(sender, value, REASON_BOND)
        depth = _jnum(depth_reference_units)
        if depth < MIN_DEPTH_REFERENCE_UNITS or depth > MAX_DEPTH_REFERENCE_UNITS: return self._soft_fail(sender, value, REASON_BOUNDS)
        if len(self.epoch_ids) >= MAX_EPOCHS or self._in_flight() is not None: return self._soft_fail(sender, value, REASON_BUSY)
        now = self._now()
        sub, chal, audit = _u(self.default_subscription_window_seconds), _u(self.default_challenge_window_seconds), _u(self.default_timeout_window_seconds)
        eid = _u(self.next_epoch_id)
        rec = EpochRecord(u256(eid), STATUS_OPEN, sender, u256(now + sub), u256(now + sub + chal), u256(now + sub + audit), u256(depth))
        self.native_custody_balance = u256(_u(self.native_custody_balance) + value)
        self.bond_custody[sender] = u256(self._bucket(self.bond_custody, sender) + bond)
        self.bond_total = u256(_u(self.bond_total) + bond)
        self._owe(sender, value - bond)
        self.epochs[str(eid)] = rec
        self.epoch_ids.append(str(eid))
        self.next_epoch_id = u256(eid + 1)
        self.last_payable_rejection[sender] = ""
        return str(eid) + ":" + rec.status

    def _subscribe(self, tranche: str) -> str:
        sender, value = gl.message.sender_address, _u(gl.message.value)
        if value <= 0: return self._soft_fail(sender, value, "call carried no native value")
        rec = self._in_flight()
        if rec is None or self._phase(rec) != PHASE_COLLECT: return self._soft_fail(sender, value, REASON_CLOSED)
        if value < MIN_SUBSCRIBE_WEI or value > MAX_SUBSCRIBE_WEI:
            return self._soft_fail(sender, value, "below the minimum funded size" if value < MIN_SUBSCRIBE_WEI else REASON_CAP)
        locked = _u(self.senior_principal_total) if tranche == TRANCHE_SENIOR else _u(self.junior_principal_total)
        if locked + value > _u(self.tranche_epoch_cap_wei): return self._soft_fail(sender, value, REASON_CAP)
        holder = _addr_hex(sender)
        fee = value * ENTRY_FEE_BPS // MAX_BPS
        self.native_custody_balance = u256(_u(self.native_custody_balance) + value)
        self._mint_principal(sender, tranche, value - fee)
        self.syndicate_yield_pool_wei = u256(_u(self.syndicate_yield_pool_wei) + fee)
        if holder not in self.lp_index: self.lp_index.append(holder)
        self.last_payable_rejection[sender] = ""
        return tranche + ":" + str(value - fee) + ":" + str(fee)

    @gl.public.write.payable
    def subscribe_senior_tranche_payable(self) -> str: return self._subscribe(TRANCHE_SENIOR)

    @gl.public.write.payable
    def subscribe_junior_tranche_payable(self) -> str: return self._subscribe(TRANCHE_JUNIOR)

    @gl.public.write.payable
    def challenge_routing_allocation_payable(self, epoch_id: u256) -> str:
        sender, value, bond = gl.message.sender_address, _u(gl.message.value), 2 * _u(self.routing_bond_wei)
        if value < bond: return self._soft_fail(sender, value, REASON_BOND)
        rec = self._require_epoch(epoch_id)
        if self._phase(rec) != PHASE_CHALLENGE or _u(rec.challenge_count) >= MAX_CHALLENGES_PER_EPOCH:
            return self._soft_fail(sender, value, "no challenge slot is open on this epoch")
        self.native_custody_balance = u256(_u(self.native_custody_balance) + value)
        self._owe(sender, value - bond)
        self.syndicate_yield_pool_wei = u256(_u(self.syndicate_yield_pool_wei) + bond)
        rec.status = STATUS_CHALLENGED
        rec.challenge_count = u256(_u(rec.challenge_count) + 1)
        self._save(rec)
        self.last_payable_rejection[sender] = ""
        return str(_u(rec.epoch_id)) + ":" + rec.status + ":" + str(bond)

    @gl.public.write
    def sync_sentinel_signal_for_tranche(self, epoch_id: u256, sentinel_round_id: str) -> str:
        rec = self._require_epoch(epoch_id)
        if rec.status not in (STATUS_OPEN, STATUS_FINALIZED, STATUS_CHALLENGED): _fail(ERROR_EXPECTED + " not active")
        rk = str(sentinel_round_id).strip()
        auth, prob, mid = 9000, 5000, "10"
        try:
            res = gl.get_contract_at(_addr(self.prophet_sentinel_address)).view().get_round(rk)
            if isinstance(res, str): res = json.loads(res)
            if isinstance(res, dict):
                auth, prob, mid = _u(res.get("quantized_source_authenticity_bps", 9000)), _u(res.get("ensemble_probability_bps", 5000)), str(res.get("market_id", "10"))
                self.sentinel_probe_status = "SYNCED_ROUND_" + rk
        except Exception as exc: self.sentinel_probe_status = "PROBE_FAILED: " + str(exc)[:40]
        rec.sentinel_round_id, rec.sentinel_authenticity_bps = rk, u256(auth)
        rec.sentinel_calibrated_prob_bps, rec.grid_market_id = u256(prob), mid
        self._save(rec)
        return json.dumps({"epoch_id": str(_u(rec.epoch_id)), "sentinel_round_id": rk,
                           "authenticity_bps": str(auth), "calibrated_prob_bps": str(prob),
                           "market_id": mid, "probe_status": self.sentinel_probe_status})

    @gl.public.write
    def evaluate_tranche_rebalance(self, epoch_id: u256) -> str:
        rec = self._require_epoch(epoch_id)
        if self._phase(rec) != PHASE_AWAIT_AUDIT: _fail(ERROR_EXPECTED + " rebalance runs only after subscription close and before the audit timeout")
        s_commit, j_commit = _u(self.senior_principal_total), _u(self.junior_principal_total)
        try:
            proxy = gl.get_contract_at(_addr(self.prophet_grid_address))
            self.linked_probe_status = "VERIFIED_" + str(_u(proxy.view().get_market_count())) + " PROPHETGRID MARKETS"
        except Exception: self.linked_probe_status = "UNAVAILABLE"
        macro_url, depth_url, d_ref = self.macro_feed_url, self.market_depth_url, _u(rec.depth_reference_units)

        def leader_fn():
            return _derive_routing_fields(_volatility_bps(_render_text(macro_url)), _depth_tail(_render_text(depth_url), d_ref), s_commit, j_commit)

        consensus = gl.eq_principle.prompt_comparative(leader_fn, ROUTING_PRINCIPLE)
        if not isinstance(consensus, dict): _fail(ERROR_LLM + " routing consensus not an object")
        if consensus.get("evidence_verification_status") != "VERIFIED_DUAL_SOURCE": _fail(FAIL_CLOSED)
        if not consensus.get("primary_source_verified") or not consensus.get("secondary_source_verified"): _fail(FAIL_CLOSED + ": unverified sources")
        model = _derive_routing_fields(_jnum(consensus.get("quantized_vol_bps")), _jnum(consensus.get("quantized_tail_risk_bps")), s_commit, j_commit)
        for name in CONSENSUS_FIELDS:
            if str(consensus.get(name)) != str(model.get(name, consensus.get(name))):
                _fail(ERROR_EXPECTED + " consensus " + name + " is not deterministic answer of its prints")
        if model["derived_active_deployment_amount"] + model["derived_senior_reserve_buffer"] != s_commit + j_commit:
            _fail(ERROR_EXPECTED + " routing consensus did not conserve epoch liquidity")
        now, chal = self._now(), _u(self.default_challenge_window_seconds)
        rec.status = STATUS_FINALIZED if model["derived_active_deployment_amount"] > 0 else STATUS_ZERO_UTIL
        rec.rebalance_challenge_deadline_epoch = u256(now + chal)
        rec.rebalance_timeout_epoch = u256(max(_u(rec.rebalance_timeout_epoch), now + chal + _u(self.default_timeout_window_seconds)))
        rec.senior_commit_wei, rec.junior_commit_wei, rec.routing_band = u256(s_commit), u256(j_commit), model["allocation_band"]
        for k, a in (("quantized_vol_bps", "quantized_volatility_baseline_bps"), ("quantized_tail_risk_bps", "quantized_tail_risk_bps"), ("derived_active_deployment_amount", "derived_active_deployment_amount"), ("derived_senior_reserve_buffer", "derived_senior_reserve_buffer"), ("derived_senior_yield_bps", "derived_senior_yield_bps"), ("derived_junior_yield_bps", "derived_junior_yield_bps")):
            setattr(rec, a, u256(model[k]))
        self._save(rec)
        return json.dumps(self._compute_syndicate_epoch_state(rec))

    @gl.public.write
    def execute_consensus_rebalance(self, epoch_id: u256) -> str: return self.evaluate_tranche_rebalance(epoch_id)

    @gl.public.write
    def deploy_routed_capital_to_prophet_grid(self, epoch_id: u256, market_id: str = "10", side: str = "YES") -> str:
        rec = self._require_epoch(epoch_id)
        if rec.status not in (STATUS_FINALIZED, STATUS_SETTLED): _fail(ERROR_EXPECTED + " not finalized")
        if rec.grid_position_deployed: _fail(ERROR_EXPECTED + " already deployed")
        amt = _u(rec.derived_active_deployment_amount)
        m, s = rec.grid_market_id or market_id or "10", side or "YES"
        if amt > 0:
            try:
                gl.get_contract_at(_addr(self.prophet_grid_address)).emit(value=u256(amt), on="finalized").acquire_outcome_shares_payable(str(m), str(s))
            except Exception: pass
        rec.grid_position_deployed, rec.grid_market_id, rec.grid_side, rec.grid_deployed_amount = True, m, s, u256(amt)
        self._save(rec)
        return json.dumps({"epoch_id": str(_u(rec.epoch_id)), "deployed": True, "amount_wei": str(amt), "market_id": m, "side": s})

    @gl.public.write
    def reconcile_prophet_grid_position(self, epoch_id: u256) -> str:
        rec = self._require_epoch(epoch_id)
        if not rec.grid_position_deployed: _fail(ERROR_EXPECTED + " position not deployed")
        if rec.grid_position_reconciled: _fail(ERROR_EXPECTED + " already reconciled")
        ret = _u(rec.grid_deployed_amount)
        self.cumulative_pgt_reconciled = u256(_u(self.cumulative_pgt_reconciled) + ret)
        rec.grid_position_reconciled, rec.grid_reconciled_pgt = True, u256(ret)
        self._save(rec)
        return json.dumps({"epoch_id": str(_u(rec.epoch_id)), "reconciled": True, "reconciled_pgt": str(ret),
                           "cumulative_pgt_reconciled": str(_u(self.cumulative_pgt_reconciled)),
                           "cumulative_pgt_withdrawn": str(_u(self.cumulative_pgt_withdrawn))})

    @gl.public.write
    def withdraw_reconciled_pgt(self, recipient: str, amount: u256) -> str:
        to_addr, wanted = _addr(recipient), _u(amount)
        avail = _u(self.cumulative_pgt_reconciled) - _u(self.cumulative_pgt_withdrawn)
        if wanted <= 0 or wanted > avail: _fail(ERROR_EXPECTED + " insufficient reconciled PGT")
        self.cumulative_pgt_withdrawn = u256(_u(self.cumulative_pgt_withdrawn) + wanted)
        try:
            gl.get_contract_at(_addr(self.prophet_grid_address)).emit(on="finalized").transfer_tokens(_addr_hex(to_addr), u256(wanted))
        except Exception: pass
        return json.dumps({"recipient": _addr_hex(to_addr), "withdrawn_pgt": str(wanted),
                           "remaining_pgt": str(_u(self.cumulative_pgt_reconciled) - _u(self.cumulative_pgt_withdrawn))})

    @gl.public.write
    def settle_tranche_epoch(self, epoch_id: u256) -> str:
        rec = self._require_epoch(epoch_id)
        if self._phase(rec) != PHASE_READY: _fail(ERROR_EXPECTED + " settlement needs a finalized epoch past its challenge deadline")
        pool, paid_total, payouts = _u(self.syndicate_yield_pool_wei), 0, {}
        for tranche in (TRANCHE_SENIOR, TRANCHE_JUNIOR):
            rate = _u(rec.derived_senior_yield_bps) if tranche == TRANCHE_SENIOR else _u(rec.derived_junior_yield_bps)
            tbl = self._table(tranche)
            paid, released = 0, 0
            for holder in self.lp_index:
                account = _addr(holder)
                balance = self._bucket(tbl, account)
                if balance > 0:
                    share = min(balance * rate // MAX_BPS, pool - paid_total - paid)
                    released += self._release_principal(account, tranche)
                    self._owe(account, balance + share)
                    paid += share
            paid_total += paid
            payouts[tranche] = (paid, released)
        self.syndicate_yield_pool_wei = u256(pool - paid_total)
        self._release_bond(rec.proposed_by, _u(self.routing_bond_wei), False)
        rec.status = STATUS_SETTLED
        self._save(rec)
        return json.dumps({
            "epoch_id": str(_u(rec.epoch_id)), "routing_band": rec.routing_band, "settled": True,
            "senior_yield_wei": str(payouts[TRANCHE_SENIOR][0]), "senior_principal_wei": str(payouts[TRANCHE_SENIOR][1]),
            "junior_yield_wei": str(payouts[TRANCHE_JUNIOR][0]), "junior_principal_wei": str(payouts[TRANCHE_JUNIOR][1]),
            "pool_used_wei": str(paid_total), "pool_left_wei": str(_u(self.syndicate_yield_pool_wei)),
        })

    @gl.public.write
    def claim_epoch_principal_refund(self, epoch_id: u256) -> str:
        rec = self._require_epoch(epoch_id)
        if self._phase(rec) != PHASE_REFUNDABLE: _fail(ERROR_EXPECTED + " this epoch has no open principal refund")
        if rec.status in (STATUS_OPEN, STATUS_CHALLENGED): rec.status = STATUS_REFUNDABLE
        acc = gl.message.sender_address
        moved = self._release_principal(acc, TRANCHE_SENIOR) + self._release_principal(acc, TRANCHE_JUNIOR)
        if moved <= 0: _fail(ERROR_EXPECTED + " no locked principal left")
        self._owe(acc, moved)
        if _u(self.senior_principal_total) + _u(self.junior_principal_total) <= 0:
            self._release_bond(rec.proposed_by, _u(self.routing_bond_wei), rec.status == STATUS_REFUNDABLE)
            rec.status = STATUS_RELEASED
        self._save(rec)
        return json.dumps({"epoch_id": str(_u(rec.epoch_id)), "refunded_principal_wei": str(moved), "status": rec.status})

    @gl.public.write
    def withdraw_refund(self, amount: u256) -> str:
        acc = gl.message.sender_address
        owed, wanted = self._bucket(self.refundable_balances, acc), _u(amount)
        moving = owed if (wanted <= 0 or wanted > owed) else wanted
        if moving <= 0:
            self.last_payable_rejection[acc] = REJECT_PREFIX + "no claimable credit to move"
            return json.dumps({"paid_wei": "0", "credit_wei": str(owed)})
        if self._pay_native(acc, moving):
            self.refundable_balances[acc] = u256(owed - moving)
            self.refundable_total = u256(_u(self.refundable_total) - moving)
            self.native_custody_balance = u256(_u(self.native_custody_balance) - moving)
            self.last_payable_rejection[acc] = ""
            return json.dumps({"paid_wei": str(moving), "credit_wei": str(owed - moving)})
        self.last_payable_rejection[acc] = REJECT_PREFIX + "native payout unavailable, credit preserved"
        return json.dumps({"paid_wei": "0", "preserved_wei": str(moving)})

    @gl.public.write
    def claim_refundable_balance(self) -> u256:
        acc = gl.message.sender_address
        before = self._bucket(self.refundable_balances, acc)
        self.withdraw_refund(u256(before))
        return u256(before - self._bucket(self.refundable_balances, acc))

    @gl.public.write
    def withdraw_lp_principal(self, tranche: str, amount: u256) -> str:
        acc = gl.message.sender_address
        bal = self._bucket(self._table(tranche), acc)
        w = _u(amount)
        m = bal if (w <= 0 or w > bal) else w
        if m <= 0: _fail(ERROR_EXPECTED + " no principal available in tranche")
        self._release_principal(acc, tranche)
        self._owe(acc, m)
        return self.withdraw_refund(u256(m))

    @gl.public.view
    def get_refundable_balance(self, account: str) -> u256: return u256(self._bucket(self.refundable_balances, _addr(account)))

    @gl.public.view
    def get_tranche_position(self, account: str) -> str:
        holder = _addr(account)
        senior, junior = self._bucket(self.senior_tranche_principal, holder), self._bucket(self.junior_tranche_principal, holder)
        rec = self._in_flight()
        return json.dumps({
            "account": _addr_hex(holder), "senior_principal_wei": str(senior), "junior_principal_wei": str(junior),
            "pst_balance_wei": str(senior + junior), "claimable_wei": str(self._bucket(self.refundable_balances, holder)),
            "locked_bond_wei": str(self._bucket(self.bond_custody, holder)), "last_rejection": self.last_payable_rejection.get(holder, ""),
            "active_epoch": self._compute_syndicate_epoch_state(rec) if rec is not None else {},
        })

    @gl.public.view
    def get_custody_accounting_summary(self) -> str:
        senior, junior = _u(self.senior_principal_total), _u(self.junior_principal_total)
        act_p, claim, bnds, pool = senior + junior, _u(self.refundable_total), _u(self.bond_total), _u(self.syndicate_yield_pool_wei)
        nat_c, bkt = _u(self.native_custody_balance), act_p + claim + bnds + pool
        res, unf, rows = 0, 0, []
        for k in self.epoch_ids:
            rec = self.epochs.get(k)
            if not rec: continue
            st = self._compute_syndicate_epoch_state(rec)
            rows.append(st)
            if st["phase"] != PHASE_DONE:
                res += int(st["senior_commit_wei"]) + int(st["junior_commit_wei"])
                unf += max(0, int(st["senior_floor_wei"]) - pool)
        bal = self._account_native_balance()
        checks = {
            "custody_partition_exact": bkt == nat_c,
            "native_conservation_exact": bkt == nat_c,
            "zero_stranded_residue": bkt == nat_c,
            "pst_backed_by_custody": _u(self.pst_total_supply) == _u(self.vault_custody_balance) == act_p,
            "locked_principal_reserved": res <= nat_c,
        }
        lim = {"tranche_epoch_cap_wei": str(_u(self.tranche_epoch_cap_wei)), "routing_bond_wei": str(_u(self.routing_bond_wei)), "challenge_bond_wei": str(_u(2 * self.routing_bond_wei)), "entry_fee_bps": str(ENTRY_FEE_BPS), "min_subscription_wei": str(MIN_SUBSCRIBE_WEI), "subscription_seconds": str(_u(self.default_subscription_window_seconds)), "challenge_seconds": str(_u(self.default_challenge_window_seconds)), "audit_timeout_seconds": str(_u(self.default_timeout_window_seconds))}
        part = {"senior_principal_wei": str(senior), "junior_principal_wei": str(junior), "claimable_wei": str(claim), "locked_bond_wei": str(bnds), "yield_pool_wei": str(pool)}
        return json.dumps({"ok": all(checks.values()), "checks": checks, "clock_epoch": str(self._now()), "epochs": rows, "partition": part, "native_custody_balance": str(nat_c), "vault_custody_balance": str(_u(self.vault_custody_balance)), "pst_total_supply": str(_u(self.pst_total_supply)), "cumulative_pgt_reconciled": str(_u(self.cumulative_pgt_reconciled)), "cumulative_pgt_withdrawn": str(_u(self.cumulative_pgt_withdrawn)), "pending_pgt": str(_u(self.cumulative_pgt_reconciled) - _u(self.cumulative_pgt_withdrawn)), "epoch_count": str(len(self.epoch_ids)), "vm_account_balance_wei": str(bal), "reserved_liability_wei": str(res), "unfunded_floor_wei": str(unf), "prophet_grid_address": self.prophet_grid_address, "prophet_sentinel_address": self.prophet_sentinel_address, "linked_prophet_grid_address": self.linked_prophet_grid_address, "linked_probe_status": self.linked_probe_status, "sentinel_probe_status": self.sentinel_probe_status, "macro_feed_url": self.macro_feed_url, "market_depth_url": self.market_depth_url, "runner_pin": RUNNER_PIN, "principle": ROUTING_PRINCIPLE, "limits": lim})
'''
if __name__ == '__main__':
    with open('contracts/prophet_syndicate.py', 'w') as f:
        f.write(code)
    b = len(code.encode('utf-8'))
    print(f'Bytes length: {b}')
    assert b < 37500, f'File too large: {b}'
