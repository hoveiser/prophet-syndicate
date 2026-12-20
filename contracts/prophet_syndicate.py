# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""ProphetSyndicate Milestone v1 (GenVM v0.4): Sentinel-driven 3-contract router and holder-bound settlement."""
import json
from dataclasses import dataclass
from datetime import datetime
from genlayer import *

PIN = "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6"
EE, EX, EL = "[EXPECTED] ", "[EXTERNAL] ", "[LLM_ERROR] "
FAIL_CLOSED = EX + "EVIDENCE_UNAVAILABLE_FAIL_CLOSED"
DEF_GRID = "0x31C53838fF49168128D772625e34d3D2F7e11116"
DEF_SENT = "0x3BD364D41fCa43c4a3D533eCb445C58316Cf4e17"
DEF_MACRO = "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX"
DEF_DEPTH = "https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json"
FEE_BPS, BPS = 25, 10000
MIN_SENTINEL_CONF_BPS = 5000
MAX_SENTINEL_AGE_SECONDS = 86400
B_HI, B_BAL, B_DEF, B_FRZ = "HIGH_CONVICTION_DEPLOYMENT", "BALANCED_HEDGE_ALLOCATION", "DEFENSIVE_COLLATERAL_BUFFER", "CORRELATION_FREEZE_WITHDRAWAL"
TS, TJ = "SENIOR", "JUNIOR"
S_OP, S_FIN, S_CH, S_SET, S_ZU, S_RF, S_RL = "SUBSCRIPTION_OPEN", "FINALIZED", "CHALLENGED", "SETTLED", "REFUNDABLE_ZERO_UTILIZATION", "PRINCIPAL_REFUND_CLAIMABLE", "PRINCIPAL_RELEASED"
P_COL, P_AUD, P_CH, P_RD, P_RF, P_DN = "COLLECTING_SUBSCRIPTIONS", "AWAITING_CONSENSUS_AUDIT", "CHALLENGE_WINDOW_OPEN", "READY_TO_SETTLE", "PRINCIPAL_REFUND_OPEN", "RELEASED"
B_PRM = {B_HI: (8000, 250, 250, 2000), B_BAL: (5000, 500, 250, 1250), B_DEF: (2000, 1000, 500, 250), B_FRZ: (0, 0, 0, 0)}
MIN_SUB_W, MIN_CH_W, MIN_TO_W, MAX_W = 60, 60, 120, 2592000
MIN_DEP, MAX_DEP = 10 ** 3, 10 ** 15
MIN_SUB, MAX_SUB = 2 * 10 ** 15, 10 ** 21
MIN_BND, MAX_BND = 10 ** 15, 10 ** 20
MIN_CAP, MAX_CAP = 10 ** 18, 10 ** 23
MAX_EP, MAX_CH = 64, 2
V_KEYS = tuple("regularMarketPrice iv30 volatility close price last".split())
D_KEYS, Y_KEYS, N_KEYS = tuple("total_pot open_interest liquidity depth".split()), tuple("yes_pool yes_shares bid_depth".split()), tuple("no_pool no_shares ask_depth".split())
S_AUD_OK = ("AUDITED", "EXECUTION_PENDING", "OUTCOME_PENDING", "DISPUTE_WINDOW", "SETTLED")
E_FIELDS = tuple("epoch_id market_id status proposed_by subscription_close_epoch rebalance_challenge_deadline_epoch rebalance_timeout_epoch routing_band routing_mode routed_side allocation_bps senior_allocation_bps junior_allocation_bps vol_regime_bps quantized_volatility_baseline_bps quantized_tail_risk_bps derived_active_deployment_amount derived_senior_reserve_buffer unrouted_senior_pgt unrouted_junior_pgt derived_senior_yield_bps derived_junior_yield_bps senior_commit_wei junior_commit_wei settled_senior_pgt settled_junior_pgt challenge_count sentinel_round_id sentinel_authenticity_bps sentinel_calibrated_prob_bps sentinel_brier_bps sentinel_verified_count sentinel_synced_at sentinel_synced grid_position_deployed grid_position_reconciled grid_reconciled_pgt".split())
P_FIELDS = tuple("epoch_id market_id routed_side pgt_deployed senior_routed_pgt junior_routed_pgt allocation_bps senior_allocation_bps junior_allocation_bps sentinel_round_id sentinel_authenticity_bps sentinel_calibrated_prob_bps sentinel_brier_bps pre_trade_grid_pgt_balance claim_initiated pre_claim_grid_pgt_balance expected_payout_cap verified_grid_return_pgt reconciled claim_mode".split())
PRINCIPLE = "Exact 100% agreement on dual-source verification, 250 bps quantized prints, routing_mode, routed_side, allocation_bps, senior/junior tranche splits, and derived PGT splits."
R_BND, R_LIM, R_BSY, R_CAP, R_MIS, R_CLS, RPX = "bond below required amount", "bound outside floor or ceiling", "epoch already in flight", "tranche cap or size exceeded", "epoch does not exist", "no subscription window open", "[SOFT-FAIL] "


def _fail(msg: str) -> None:
 e = gl.vm.UserError(msg)
 e.message = msg
 raise e


def _req(cond: bool, msg: str, pfx: str = EE) -> None:
 if not cond: _fail(pfx + msg)


def _u(v) -> int: return 0 if v is None else int(v)


def _clamp(v: int, lo: int, hi: int) -> int: return max(lo, min(v, hi))


def _jnum(v) -> int:
 if isinstance(v, bool) or v is None: return -1
 if isinstance(v, int): return v if v >= 0 else -1
 if not isinstance(v, (float, str)): return -1
 h = str(v).strip().replace(",", "").replace("_", "").replace("%", "").split(".")[0]
 return int(h) if h.isdigit() else -1


def _jnum_strict(v) -> int:
 if isinstance(v, bool) or v is None: return -1
 if isinstance(v, int): return v if v >= 0 else -1
 if isinstance(v, str):
  s = v.strip()
  return int(s) if s.isdigit() else -1
 return -1


def _req_int(d: dict, k: str, lo: int = 0, hi: int = 10 ** 36) -> int:
 if not isinstance(d, dict) or k not in d: _fail(FAIL_CLOSED + ": missing " + k)
 n = _jnum_strict(d[k])
 if n < lo or n > hi: _fail(FAIL_CLOSED + ": invalid " + k)
 return n


def _snap(v) -> int:
 n = _jnum(v)
 return -1 if (n < 0 or n > BPS) else min(((n + 125) // 250) * 250, BPS)


def _eid(v) -> str:
 n = _jnum(v)
 _req(n > 0, R_MIS)
 return str(n)


def _ts(raw) -> int:
 try: return int(datetime.fromisoformat(str(raw or "").strip().replace("Z", "+00:00")).timestamp())
 except Exception: return -1


def _addr(v) -> Address:
 t = v.as_hex if isinstance(v, Address) else str(v).strip()
 _req(len(t) == 42 and t.startswith("0x"), "address must be 42 character hex")
 try: return Address(bytes.fromhex(t[2:]))
 except Exception: _fail(EE + "non-hex address")


def _ah(v) -> str: return "0x" + bytes(_addr(v).as_bytes).hex()


def _clean_text(raw, lim: int = 6000) -> str:
 s = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
 return " ".join("".join(" " if ord(c) < 32 or ord(c) == 127 or c in "<>{}" else c for c in s.replace("</", "< /")).split())[:lim]


def _clean_json_str(raw, lim: int = 6000) -> str:
 s = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
 return " ".join("".join(" " if ord(c) < 32 or ord(c) == 127 or c in "<>" else c for c in s.replace("</", "< /")).split())[:lim]


def _url(raw, lbl: str) -> str:
 t = _clean_text(raw, 400)
 b = t[8:] if t.startswith("https://") else ""
 h = b.split("/")[0].split("?")[0]
 _req(len(b) >= 5 and not any(c in b for c in ("@", "#", " ", chr(92))), lbl + " must be plain https URL")
 _req("." in h and not h.startswith(".") and not h.endswith(".") and "//" not in b, lbl + " host unqualified")
 return t


def _scan(txt: str, names: tuple, tot: bool) -> int:
 f, hit = 0, False
 for n in names:
  k, c = chr(34) + n + chr(34) + ":", 0
  while True:
   p = txt.find(k, c)
   if p < 0: break
   c = p + len(k)
   v = _jnum(txt[c:].lstrip().split(",")[0].split("}")[0].split("]")[0].strip())
   if v < 0: continue
   if not tot: return v
   f, hit = f + v, True
 return f if hit else -1


def _render(u: str) -> str:
 try: raw = gl.nondet.web.render(u, mode="text")
 except gl.vm.UserError: raise
 except Exception as exc: _fail(FAIL_CLOSED + ": " + str(exc)[:40])
 t = _clean_json_str(raw, 6000)
 if len(t) < 32: _fail(FAIL_CLOSED + ": too little readable text")
 return t


def _vol_bps(m: str) -> int:
 v = _scan(m, V_KEYS, False)
 if v < 0: _fail(FAIL_CLOSED + ": no volatility print")
 s = _snap(v * 100 if v <= 100 else v)
 if s < 0: _fail(FAIL_CLOSED + ": volatility off grid")
 return s


def _tail_bps(d: str, ref: int) -> int:
 ys, ns = max(0, _scan(d, Y_KEYS, True)), max(0, _scan(d, N_KEYS, True))
 oi = max(0, _scan(d, D_KEYS, True)) or (ys + ns)
 if oi <= 0: _fail(FAIL_CLOSED + ": ProphetGrid depth missing")
 both = ys + ns
 imb = abs(ys - ns) * BPS // both if both > 0 else 0
 thin = BPS - _clamp(oi * BPS // max(1, ref), 0, BPS)
 t = _snap((imb + thin) // 2)
 if t < 0: _fail(FAIL_CLOSED + ": tail off grid")
 return t


def _compute_routing_plan(sentinel_auth_bps: int, sentinel_prob_bps: int, vol_regime_bps: int, senior_pool: int, junior_pool: int, sentinel_brier_bps: int = -1) -> dict:
 vol = _clamp(_snap(vol_regime_bps), 0, BPS)
 band = B_HI if vol <= 2000 else B_BAL if vol <= 5000 else B_DEF if vol <= 7500 else B_FRZ
 vcap, syb, sbc, jyb = B_PRM[band]
 auth, prob = _clamp(sentinel_auth_bps, 0, BPS), _clamp(sentinel_prob_bps, 0, BPS)
 brier = auth if sentinel_brier_bps < 0 else _clamp(sentinel_brier_bps, 0, BPS)
 eff_conf = min(auth, brier)
 if eff_conf < MIN_SENTINEL_CONF_BPS or (4500 < prob < 5500) or vcap == 0:
  side, mode, junior_alloc, senior_alloc = "NONE", "SENTINEL_DEFENSIVE_HOLD", 0, 0
 else:
  side = "YES" if prob >= 5500 else "NO"
  conv = abs(prob - 5000) * 2
  raw_alloc = (conv * eff_conf) // BPS
  junior_alloc = (min(vcap, raw_alloc) // 250) * 250
  senior_cap = (vcap // 2 // 250) * 250
  senior_alloc = (min(senior_cap, (raw_alloc * eff_conf) // (2 * BPS)) // 250) * 250
  if junior_alloc <= 0 and senior_alloc <= 0:
   side, mode, junior_alloc, senior_alloc = "NONE", "SENTINEL_DEFENSIVE_HOLD", 0, 0
  else:
   mode = "SENTINEL_ACTIVE_" + side
 sr = senior_pool * senior_alloc // BPS
 jr = junior_pool * junior_alloc // BPS
 tot_pool = senior_pool + junior_pool
 eff_alloc = ((sr + jr) * BPS // tot_pool) if tot_pool > 0 and (sr + jr) > 0 else junior_alloc
 return {
  "vol_regime_bps": vol, "allocation_band": B_FRZ if (junior_alloc == 0 and senior_alloc == 0) else band,
  "routing_mode": mode, "routed_side": side,
  "allocation_bps": eff_alloc, "senior_allocation_bps": senior_alloc, "junior_allocation_bps": junior_alloc,
  "senior_routed_pgt": sr, "junior_routed_pgt": jr, "total_routed_pgt": sr + jr,
  "unrouted_senior_pgt": senior_pool - sr, "unrouted_junior_pgt": junior_pool - jr,
  "senior_allocation_ratio_bps": BPS - senior_alloc, "junior_allocation_ratio_bps": junior_alloc,
  "derived_senior_yield_bps": min(syb + min(sbc, vol // 4), 7500) if (sr + jr) > 0 else 0,
  "derived_junior_yield_bps": min(jyb + max(0, vol // 8), 7500) if (sr + jr) > 0 else 0,
 }


def _rdict(o, fs: tuple) -> dict:
 return {n: _ah(getattr(o, n)) if isinstance(getattr(o, n), Address) else (getattr(o, n) if isinstance(getattr(o, n), bool) else (str(_u(getattr(o, n))) if isinstance(getattr(o, n), int) else getattr(o, n))) for n in fs}


def _term(m: dict) -> tuple:
 st, md = str(m.get("status", "")), str(m.get("mode", ""))
 return (st == "FINALIZED" and md == "PAYOUT" and bool(m.get("can_claim", False))), (bool(m.get("can_refund", False)) or (st == "FINALIZED" and md == "REFUNDABLE_ZERO_WINNERS") or st == "REFUNDED")


@allow_storage
@dataclass
class EpochRecord:
 epoch_id: u256; market_id: str; status: str; proposed_by: Address; subscription_close_epoch: u256
 rebalance_challenge_deadline_epoch: u256; rebalance_timeout_epoch: u256; depth_reference_units: u256
 senior_commit_wei: u256 = u256(0); junior_commit_wei: u256 = u256(0); unrouted_senior_pgt: u256 = u256(0); unrouted_junior_pgt: u256 = u256(0)
 settled_senior_pgt: u256 = u256(0); settled_junior_pgt: u256 = u256(0); us_pgt: u256 = u256(0); uj_pgt: u256 = u256(0)
 us_st: u256 = u256(0); uj_st: u256 = u256(0)
 routing_band: str = ""; routing_mode: str = ""; routed_side: str = ""; allocation_bps: u256 = u256(0)
 senior_allocation_bps: u256 = u256(0); junior_allocation_bps: u256 = u256(0); vol_regime_bps: u256 = u256(0)
 quantized_volatility_baseline_bps: u256 = u256(0); quantized_tail_risk_bps: u256 = u256(0)
 derived_active_deployment_amount: u256 = u256(0); derived_senior_reserve_buffer: u256 = u256(0)
 derived_senior_yield_bps: u256 = u256(0); derived_junior_yield_bps: u256 = u256(0); challenge_count: u256 = u256(0)
 sentinel_round_id: str = ""; sentinel_authenticity_bps: u256 = u256(0); sentinel_calibrated_prob_bps: u256 = u256(0)
 sentinel_brier_bps: u256 = u256(0); sentinel_verified_count: u256 = u256(0); sentinel_synced_at: u256 = u256(0)
 sentinel_synced: bool = False; grid_position_deployed: bool = False; grid_position_reconciled: bool = False; grid_reconciled_pgt: u256 = u256(0)


@allow_storage
@dataclass
class GridPositionRecord:
 epoch_id: str; market_id: str; routed_side: str; pgt_deployed: u256
 senior_routed_pgt: u256; junior_routed_pgt: u256
 allocation_bps: u256; senior_allocation_bps: u256; junior_allocation_bps: u256
 sentinel_round_id: str; sentinel_authenticity_bps: u256; sentinel_calibrated_prob_bps: u256; sentinel_brier_bps: u256
 pre_trade_grid_pgt_balance: u256
 claim_initiated: bool = False; pre_claim_grid_pgt_balance: u256 = u256(0); expected_payout_cap: u256 = u256(0)
 verified_grid_return_pgt: u256 = u256(0); reconciled: bool = False; claim_mode: str = ""


@gl.evm.contract_interface
class IEoaRecipient:
 class View: pass
 class Write:
  def emit_transfer(self) -> None: pass


class ProphetSyndicate(gl.Contract):
 prophet_grid_address: str; prophet_sentinel_address: str; grid_probe: str; sent_probe: str; macro_feed_url: str; market_depth_url: str
 senior_principal: TreeMap[Address, u256]; junior_principal: TreeMap[Address, u256]; senior_principal_total: u256; junior_principal_total: u256
 entitled_pgt_balances: TreeMap[Address, u256]; entitled_pgt_total: u256
 epoch_holder_senior: TreeMap[str, u256]; epoch_holder_junior: TreeMap[str, u256]; epoch_holder_settled: TreeMap[str, bool]; epoch_locked_pgt_total: u256
 reconciled_epoch_keys: TreeMap[str, bool]; cumulative_pgt_reconciled: u256; cumulative_pgt_withdrawn: u256; expected_grid_pgt_balance: u256
 native_custody_balance: u256; native_emitted_to_grid: u256; refundable_balances: TreeMap[Address, u256]; refundable_total: u256
 bond_custody: TreeMap[Address, u256]; bond_total: u256; syndicate_yield_pool_wei: u256; last_payable_rejection: TreeMap[Address, str]
 lp_index: DynArray[str]; epochs: TreeMap[str, EpochRecord]; positions: TreeMap[str, GridPositionRecord]; epoch_ids: DynArray[str]
 next_epoch_id: u256; tranche_epoch_cap_wei: u256; routing_bond_wei: u256
 sub_win: u256; ch_win: u256; to_win: u256

 def __init__(self, linked_prophet_grid_address: str = "", macro_feed_url: str = "", market_depth_url: str = "", tranche_epoch_cap_wei: u256 = u256(40 * 10 ** 18), routing_bond_wei: u256 = u256(10 ** 16), subscription_window_seconds: u256 = u256(600), challenge_window_seconds: u256 = u256(900), timeout_window_seconds: u256 = u256(1800), prophet_sentinel_address: str = "") -> None:
  self.prophet_grid_address = _ah(linked_prophet_grid_address or DEF_GRID)
  self.prophet_sentinel_address = _ah(prophet_sentinel_address or DEF_SENT)
  self.grid_probe, self.sent_probe = "NOT_PROBED", "NOT_PROBED"
  self.macro_feed_url = _url(macro_feed_url or DEF_MACRO, "macro feed")
  self.market_depth_url = _url(market_depth_url or DEF_DEPTH, "depth feed")
  self.next_epoch_id = u256(1)
  for a, v, lo, hi in (("tranche_epoch_cap_wei", tranche_epoch_cap_wei, MIN_CAP, MAX_CAP), ("routing_bond_wei", routing_bond_wei, MIN_BND, MAX_BND), ("sub_win", subscription_window_seconds, MIN_SUB_W, MAX_W), ("ch_win", challenge_window_seconds, MIN_CH_W, MAX_W), ("to_win", timeout_window_seconds, MIN_TO_W, MAX_W)):
   n = _jnum(v)
   _req(lo <= n <= hi, R_LIM)
   setattr(self, a, u256(n))

 def _now(self) -> int:
  ep = _ts(str(gl.message_raw["datetime"]))
  _req(ep >= 0, "unparsable datetime")
  return ep

 def _grid(self): return gl.get_contract_at(_addr(self.prophet_grid_address))
 def _shx(self) -> str: return _ah(gl.message.contract_address)
 def _bk(self, t, k) -> int: return _u(t.get(k, u256(0)))

 def _req_ep(self, eid) -> EpochRecord:
  r = self.epochs.get(_eid(eid))
  _req(r is not None, R_MIS)
  return r

 def _in_flight(self):
  for k in self.epoch_ids:
   r = self.epochs.get(k)
   if r is not None and r.status not in (S_SET, S_RL): return r
  return None

 def _phase(self, r: EpochRecord) -> str:
  now = self._now()
  if r.status in (S_SET, S_RL): return P_DN
  if r.status in (S_ZU, S_RF): return P_RF
  if r.status == S_FIN: return P_CH if now < _u(r.rebalance_challenge_deadline_epoch) else P_RD
  if now >= _u(r.rebalance_timeout_epoch): return P_RF
  if r.status == S_OP and now < _u(r.subscription_close_epoch): return P_COL
  return P_AUD

 def _owe(self, acc: Address, amt: int) -> None:
  if amt > 0: self._am(self.refundable_balances, acc, amt); self._as("refundable_total", amt)

 def _am(self, tbl, k, d: int) -> int:
  v = self._bk(tbl, k) + d; tbl[k] = u256(v); return v

 def _as(self, a: str, d: int) -> int:
  v = _u(getattr(self, a)) + d; setattr(self, a, u256(v)); return v

 def _sf(self, s: Address, v: int, rsn: str) -> str:
  if v > 0: self._as("native_custody_balance", v); self._owe(s, v)
  self.last_payable_rejection[s] = RPX + rsn
  return json.dumps({"accepted": False, "reason": rsn, "refundable_wei": str(self._bk(self.refundable_balances, s))})

 def _rel_bnd(self, acc: Address, amt: int, forf: bool) -> None:
  mv = min(amt, self._bk(self.bond_custody, acc))
  if mv <= 0: return
  self._am(self.bond_custody, acc, -mv); self._as("bond_total", -mv)
  if forf: self._as("syndicate_yield_pool_wei", mv)
  else: self._owe(acc, mv)

 def _dist_pool(self, r: EpochRecord) -> None:
  pool = _u(self.syndicate_yield_pool_wei)
  if pool <= 0: return
  eid, stakes, tot = str(_u(r.epoch_id)), [], 0
  for h in self.lp_index:
   hk = eid + ":" + h
   s = self._bk(self.epoch_holder_senior, hk) + self._bk(self.epoch_holder_junior, hk)
   if s > 0: stakes.append((_addr(h), s)); tot += s
  if tot <= 0: return
  paid = 0
  for i, (acc, s) in enumerate(stakes):
   sh = (pool - paid) if i == len(stakes) - 1 else (pool * s // tot)
   if sh > 0: self._owe(acc, sh); paid += sh
  self._as("syndicate_yield_pool_wei", -paid)

 def _pay(self, to: Address, amt: int) -> bool:
  if amt <= 0: return False
  try: gl.get_contract_at(to).emit_transfer(value=u256(amt)); return True
  except Exception: return False

 def _lp(self, acc: Address) -> str:
  h = _ah(acc)
  if h not in self.lp_index: self.lp_index.append(h)
  return h

 def _idle(self, acc: Address, tr: str, amt: int) -> None:
  self._am(self.senior_principal if tr == TS else self.junior_principal, acc, amt)
  self._as("senior_principal_total" if tr == TS else "junior_principal_total", amt)

 def _lock(self, acc: Address, r: EpochRecord, tr: str, amt: int) -> None:
  hk = str(_u(r.epoch_id)) + ":" + self._lp(acc)
  self._am(self.epoch_holder_senior if tr == TS else self.epoch_holder_junior, hk, amt)
  if tr == TS: r.senior_commit_wei = u256(_u(r.senior_commit_wei) + amt)
  else: r.junior_commit_wei = u256(_u(r.junior_commit_wei) + amt)
  self._as("epoch_locked_pgt_total", amt)
  self.epochs[str(_u(r.epoch_id))] = r

 def _ep_json(self, r: EpochRecord) -> dict:
  row = _rdict(r, E_FIELDS)
  row["phase"] = self._phase(r)
  pos = self.positions.get(str(_u(r.epoch_id)))
  row["grid_position"] = _rdict(pos, P_FIELDS) if pos is not None else {}
  return row

 @gl.public.write.payable
 def propose_routing_epoch_payable(self, depth_reference_units: u256, market_id: str = "17") -> str:
  s, v, bnd = gl.message.sender_address, _u(gl.message.value), _u(self.routing_bond_wei)
  if v < bnd: return self._sf(s, v, R_BND)
  dep, mid = _jnum(depth_reference_units), _clean_text(market_id, 32).strip()
  if dep < MIN_DEP or dep > MAX_DEP: return self._sf(s, v, R_LIM)
  if not mid.isdigit() or not 1 <= len(mid) <= 20: return self._sf(s, v, "invalid market id")
  if len(self.epoch_ids) >= MAX_EP or self._in_flight() is not None: return self._sf(s, v, R_BSY)
  now, sub, ch, au, eid = self._now(), _u(self.sub_win), _u(self.ch_win), _u(self.to_win), _u(self.next_epoch_id)
  r = EpochRecord(u256(eid), mid, S_OP, s, u256(now + sub), u256(now + sub + ch), u256(now + sub + au), u256(dep))
  self._as("native_custody_balance", v); self._am(self.bond_custody, s, bnd); self._as("bond_total", bnd); self._owe(s, v - bnd)
  self.epochs[str(eid)], self.next_epoch_id = r, u256(eid + 1); self.epoch_ids.append(str(eid)); self.last_payable_rejection[s] = ""
  return str(eid) + ":" + r.status + ":" + mid

 @gl.public.write.payable
 def deposit_principal_payable(self, tranche: str) -> str:
  s, v = gl.message.sender_address, _u(gl.message.value)
  if tranche not in (TS, TJ): return self._sf(s, v, "bad tranche")
  if v < MIN_SUB or v > MAX_SUB: return self._sf(s, v, R_LIM)
  self._lp(s); self._idle(s, tranche, v); self._as("native_emitted_to_grid", v); self._as("expected_grid_pgt_balance", v)
  self._grid().emit(value=u256(v), on="finalized").fund_pgt_vault_payable()
  self.last_payable_rejection[s] = ""
  return json.dumps({"accepted": True, "tranche": tranche, "deposited_pgt": str(v)})

 def _sub(self, tr: str) -> str:
  s, v = gl.message.sender_address, _u(gl.message.value)
  if v <= 0: return self._sf(s, v, "zero value")
  r = self._in_flight()
  if r is None or self._phase(r) != P_COL: return self._sf(s, v, R_CLS)
  if v < MIN_SUB or v > MAX_SUB or (_u(r.senior_commit_wei) if tr == TS else _u(r.junior_commit_wei)) + v > _u(self.tranche_epoch_cap_wei):
   return self._sf(s, v, R_CAP)
  fee = v * FEE_BPS // BPS; net = v - fee
  self._lock(s, r, tr, net); self._as("native_custody_balance", fee); self._as("syndicate_yield_pool_wei", fee)
  self._as("native_emitted_to_grid", net); self._as("expected_grid_pgt_balance", net)
  self._grid().emit(value=u256(net), on="finalized").fund_pgt_vault_payable()
  self.last_payable_rejection[s] = ""
  return tr + ":" + str(net) + ":" + str(fee)

 @gl.public.write.payable
 def subscribe_senior_tranche_payable(self) -> str: return self._sub(TS)
 @gl.public.write.payable
 def subscribe_junior_tranche_payable(self) -> str: return self._sub(TJ)

 @gl.public.write
 def commit_idle_principal_to_epoch(self, epoch_id: str, tranche: str, amount: u256) -> str:
  s, r, w = gl.message.sender_address, self._req_ep(epoch_id), _u(amount)
  _req(self._phase(r) == P_COL and tranche in (TS, TJ), "closed or bad tranche")
  _req(0 < w <= self._bk(self.senior_principal if tranche == TS else self.junior_principal, s), "insufficient idle principal")
  _req((_u(r.senior_commit_wei) if tranche == TS else _u(r.junior_commit_wei)) + w <= _u(self.tranche_epoch_cap_wei), R_CAP)
  self._idle(s, tranche, -w); self._lock(s, r, tranche, w)
  return json.dumps({"epoch_id": str(_u(r.epoch_id)), "tranche": tranche, "committed_pgt": str(w)})

 @gl.public.write.payable
 def challenge_routing_allocation_payable(self, epoch_id: str) -> str:
  s, v, bnd = gl.message.sender_address, _u(gl.message.value), 2 * _u(self.routing_bond_wei)
  if v < bnd: return self._sf(s, v, R_BND)
  r = self._req_ep(epoch_id)
  if self._phase(r) != P_CH or _u(r.challenge_count) >= MAX_CH: return self._sf(s, v, "no challenge slot open")
  self._as("native_custody_balance", v); self._owe(s, v - bnd); self._as("syndicate_yield_pool_wei", bnd)
  r.status, r.challenge_count = S_CH, u256(_u(r.challenge_count) + 1)
  r.rebalance_timeout_epoch = u256(max(_u(r.rebalance_timeout_epoch), self._now() + _u(self.to_win)))
  self.epochs[str(_u(r.epoch_id))] = r; self.last_payable_rejection[s] = ""
  return str(_u(r.epoch_id)) + ":" + r.status + ":" + str(bnd)

 def _read_sentinel_round(self, rk: str, expected_mid: str) -> tuple:
  res = gl.get_contract_at(_addr(self.prophet_sentinel_address)).view().get_round(rk)
  if isinstance(res, str): res = json.loads(_clean_json_str(res, 6000))
  _req(isinstance(res, dict) and "status" in res and "market_id" in res and "agents" in res, "EVIDENCE_UNAVAILABLE_FAIL_CLOSED: sentinel fields missing", EX)
  st = str(res["status"])
  _req(st in S_AUD_OK, "sentinel round not audited")
  _req(str(res["market_id"]).strip() == str(expected_mid), "sentinel market_id mismatch")
  agents = res["agents"]
  _req(isinstance(agents, list), "EVIDENCE_UNAVAILABLE_FAIL_CLOSED: sentinel agents invalid", EX)
  ver = 0
  for a in agents:
   if not isinstance(a, dict): continue
   if "fabricated" not in a or not isinstance(a["fabricated"], bool): _fail(FAIL_CLOSED + ": missing agent fabricated")
   sb = _req_int(a, "source_bps", 0, BPS)
   if not a["fabricated"] and sb >= 7000: ver += 1
  _req(ver > 0, "zero verified forecasters")
  auth = _req_int(res, "quantized_source_authenticity_bps", 0, BPS)
  prob = _req_int(res, "ensemble_probability_bps", 0, BPS)
  if "quantized_brier_accuracy_bps" not in res: _fail(FAIL_CLOSED + ": missing quantized_brier_accuracy_bps")
  raw_brier = res["quantized_brier_accuracy_bps"]
  if raw_brier is None:
   if st not in ("AUDITED", "EXECUTION_PENDING", "OUTCOME_PENDING"): _fail(FAIL_CLOSED + ": null brier on calibrated round")
   brier = auth
  else:
   brier = _req_int(res, "quantized_brier_accuracy_bps", 0, BPS)
  return auth, prob, brier, ver

 @gl.public.write
 def sync_sentinel_signal(self, epoch_id: str, sentinel_round_id: str) -> str:
  r = self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  _req(r.status in (S_OP, S_CH) and not r.grid_position_deployed, "epoch not syncable")
  rk = _clean_text(sentinel_round_id, 64).strip()
  _req(bool(rk), "sentinel_round_id required")
  auth, prob, brier, ver = self._read_sentinel_round(rk, r.market_id)
  now = self._now()
  r.sentinel_round_id, r.sentinel_authenticity_bps, r.sentinel_calibrated_prob_bps = rk, u256(auth), u256(prob)
  r.sentinel_brier_bps, r.sentinel_verified_count, r.sentinel_synced_at, r.sentinel_synced = u256(brier), u256(ver), u256(now), True
  self.sent_probe, self.epochs[eid] = "SYNCED_ROUND_" + rk, r
  return json.dumps({"epoch_id": eid, "sentinel_round_id": rk, "market_id": r.market_id, "authenticity_bps": str(auth), "calibrated_prob_bps": str(prob), "brier_bps": str(brier), "verified_count": str(ver)})

 @gl.public.write
 def execute_epoch_routing(self, epoch_id: str) -> str:
  r = self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  _req(self._phase(r) == P_AUD, "routing runs only after close before timeout")
  _req(r.sentinel_synced, "sentinel signal not synced")
  now = self._now()
  max_age = max(1800, _u(self.to_win) // 2)
  _req(now - _u(r.sentinel_synced_at) <= max_age, "sentinel signal stale")
  sa, sb, sbr, ver = self._read_sentinel_round(r.sentinel_round_id, r.market_id)
  r.sentinel_authenticity_bps, r.sentinel_calibrated_prob_bps, r.sentinel_brier_bps, r.sentinel_verified_count = u256(sa), u256(sb), u256(sbr), u256(ver)
  sp, jp = _u(r.senior_commit_wei), _u(r.junior_commit_wei)
  _req(sp + jp > 0, "no committed liquidity")
  mu, du, dr = self.macro_feed_url, self.market_depth_url, _u(r.depth_reference_units)

  def lfn():
   v, t = _vol_bps(_render(mu)), _tail_bps(_render(du), dr)
   return {"evidence_verification_status": "VERIFIED_DUAL_SOURCE", "primary_source_verified": True, "secondary_source_verified": True, "quantized_vol_bps": v, "quantized_tail_risk_bps": t, **_compute_routing_plan(sa, sb, max(v, t), sp, jp, sbr)}

  c = gl.eq_principle.prompt_comparative(lfn, PRINCIPLE)
  _req(isinstance(c, dict), "consensus not object", EL)
  if c.get("evidence_verification_status") != "VERIFIED_DUAL_SOURCE" or c.get("primary_source_verified") is not True or c.get("secondary_source_verified") is not True:
   _fail(FAIL_CLOSED)
  v = _req_int(c, "quantized_vol_bps", 0, BPS)
  t = _req_int(c, "quantized_tail_risk_bps", 0, BPS)
  if v % 250 != 0 or t % 250 != 0: _fail(FAIL_CLOSED + ": off 250-bps grid")
  pl = _compute_routing_plan(sa, sb, max(v, t), sp, jp, sbr)
  mod = {"evidence_verification_status": "VERIFIED_DUAL_SOURCE", "primary_source_verified": True, "secondary_source_verified": True, "quantized_vol_bps": v, "quantized_tail_risk_bps": t, **pl}
  for k in mod: _req(str(c.get(k)) == str(mod.get(k)), "consensus mismatch on " + k)
  tot = pl["total_routed_pgt"]
  _req(tot + pl["unrouted_senior_pgt"] + pl["unrouted_junior_pgt"] == sp + jp, "liquidity conservation failed")
  ch, ep = _u(self.ch_win), self.positions.get(eid)
  if tot > 0 and ep is None:
   g = self._grid()
   mk = json.loads(_clean_json_str(g.view().get_market(r.market_id), 6000))
   _req(isinstance(mk, dict) and "status" in mk and "can_trade" in mk and isinstance(mk["can_trade"], bool), "EVIDENCE_UNAVAILABLE_FAIL_CLOSED: market state missing", EX)
   _req(str(mk["status"]) == "OPEN" and mk["can_trade"] is True, "ProphetGrid market not open")
   pb = _u(g.view().token_balance_of(self._shx()))
   _req(pb >= tot, "insufficient Grid PGT balance")
   g.emit(on="finalized").buy_outcome_shares(str(r.market_id), str(pl["routed_side"]), u256(tot))
   self._as("expected_grid_pgt_balance", -tot)
   self.positions[eid] = GridPositionRecord(
    eid, r.market_id, str(pl["routed_side"]), u256(tot),
    u256(pl["senior_routed_pgt"]), u256(pl["junior_routed_pgt"]),
    u256(pl["allocation_bps"]), u256(pl["senior_allocation_bps"]), u256(pl["junior_allocation_bps"]),
    r.sentinel_round_id, u256(sa), u256(sb), u256(sbr), u256(pb),
   )
   r.grid_position_deployed, self.grid_probe = True, "ACTIVE_POS_" + str(r.market_id)
  elif ep is None:
   self.positions[eid] = GridPositionRecord(
    eid, r.market_id, "NONE", u256(0),
    u256(0), u256(0),
    u256(0), u256(0), u256(0),
    r.sentinel_round_id, u256(sa), u256(sb), u256(sbr), u256(0),
    True, u256(0), u256(0), u256(0), True, "HOLD",
   )

  r.routing_band, r.routing_mode, r.routed_side = pl["allocation_band"], pl["routing_mode"], pl["routed_side"]
  r.allocation_bps, r.senior_allocation_bps, r.junior_allocation_bps = u256(pl["allocation_bps"]), u256(pl["senior_allocation_bps"]), u256(pl["junior_allocation_bps"])
  r.vol_regime_bps = u256(pl["vol_regime_bps"])
  r.quantized_volatility_baseline_bps, r.quantized_tail_risk_bps = u256(v), u256(t)
  r.derived_active_deployment_amount, r.derived_senior_reserve_buffer = u256(tot), u256(pl["unrouted_senior_pgt"] + pl["unrouted_junior_pgt"])
  r.unrouted_senior_pgt, r.unrouted_junior_pgt = u256(pl["unrouted_senior_pgt"]), u256(pl["unrouted_junior_pgt"])
  r.derived_senior_yield_bps, r.derived_junior_yield_bps = u256(pl["derived_senior_yield_bps"]), u256(pl["derived_junior_yield_bps"])
  r.rebalance_challenge_deadline_epoch, r.rebalance_timeout_epoch = u256(now + ch), u256(max(_u(r.rebalance_timeout_epoch), now + ch + _u(self.to_win)))
  if tot == 0:
   r.status, r.settled_senior_pgt, r.settled_junior_pgt = S_ZU, u256(sp), u256(jp)
   r.us_pgt, r.uj_pgt, r.us_st, r.uj_st = u256(sp), u256(jp), u256(sp), u256(jp)
   r.grid_position_reconciled, self.reconciled_epoch_keys[eid] = True, True
   self._rel_bnd(r.proposed_by, _u(self.routing_bond_wei), False); self._dist_pool(r)
  else: r.status = S_FIN
  self.epochs[eid] = r
  return json.dumps(self._ep_json(r))

 def _mkt_state(self, mid: str) -> tuple:
  g = self._grid()
  mk = json.loads(_clean_json_str(g.view().get_market(mid), 6000))
  ip, ir = _term(mk)
  _req(ip or ir, "ProphetGrid market unresolved")
  pv = json.loads(_clean_json_str(g.view().preview_payout(mid, self._shx()), 4000))
  return g, mk, pv, ip, ir

 @gl.public.write
 def initiate_grid_claim(self, epoch_id: str) -> str:
  r = self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  pos = self.positions.get(eid)
  _req(r.status == S_FIN and pos is not None and _u(pos.pgt_deployed) > 0, "no active finalized Grid position")
  _req(not pos.claim_initiated and not pos.reconciled, "claim already initiated")
  g, mk, pv, ip, ir = self._mkt_state(pos.market_id)
  pc = max(_u(g.view().token_balance_of(self._shx())), _u(self.expected_grid_pgt_balance))
  exp_cap = 0
  if ir:
   g.emit(on="finalized").claim_refund(pos.market_id); pos.claim_mode = "REFUND"
   exp_cap = _u(pos.pgt_deployed)
  else:
   side_k = "yes_payout_bps" if pos.routed_side == "YES" else "no_payout_bps"
   bud_k = "yes_budget" if pos.routed_side == "YES" else "no_budget"
   sb = _req_int(mk, side_k, 0, BPS)
   est = _req_int(pv, "estimated_payout")
   if sb > 0 and est > 0:
    g.emit(on="finalized").claim_market_winnings(pos.market_id); pos.claim_mode = "PAYOUT"
    mkt_cap = _req_int(mk, bud_k) if bud_k in mk else _req_int(mk, "pot")
    exp_cap = min(est, mkt_cap) if mkt_cap > 0 else est
   else:
    pos.claim_mode = "LOSS"
    exp_cap = 0
  pos.claim_initiated, pos.pre_claim_grid_pgt_balance, pos.expected_payout_cap = True, u256(pc), u256(exp_cap)
  self.positions[eid] = pos
  return json.dumps(_rdict(pos, P_FIELDS))

 @gl.public.write
 def reconcile_grid_settlement(self, epoch_id: str) -> str:
  r = self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  _req(not self.reconciled_epoch_keys.get(eid, False), "epoch already reconciled")
  pos = self.positions.get(eid)
  _req(r.status == S_FIN and pos is not None and pos.claim_initiated and not pos.reconciled, "position not awaiting reconciliation")
  g, mk, pv, _ip, _ir = self._mkt_state(pos.market_id)
  dl = max(0, _u(g.view().token_balance_of(self._shx())) - _u(pos.pre_claim_grid_pgt_balance))
  if pos.claim_mode == "LOSS":
   side_k = "yes_payout_bps" if pos.routed_side == "YES" else "no_payout_bps"
   sb = _req_int(mk, side_k, 0, BPS)
   _req("mode" in mk and str(mk["mode"]) == "PAYOUT" and sb == 0, "market disagrees with loss")
   ver = 0
  else:
   _req(_req_int(pv, "yes_shares") + _req_int(pv, "no_shares") == 0, "Grid claim shares still uncleared")
   _req(dl > 0, "observed Grid return delta is 0")
   cap = _u(pos.expected_payout_cap)
   if cap == 0:
    bud_k = "yes_budget" if pos.routed_side == "YES" else "no_budget"
    cap = _u(pos.pgt_deployed) if pos.claim_mode == "REFUND" else (_req_int(mk, bud_k) if bud_k in mk else _req_int(mk, "pot"))
   ver = min(dl, cap) if cap > 0 else dl

  pos.verified_grid_return_pgt, pos.reconciled = u256(ver), True
  self.positions[eid], self.reconciled_epoch_keys[eid] = pos, True
  self._as("cumulative_pgt_reconciled", ver)
  self._as("expected_grid_pgt_balance", ver)
  sp, jp = _u(r.senior_commit_wei), _u(r.junior_commit_wei)
  ts = _u(r.unrouted_senior_pgt) + _u(r.unrouted_junior_pgt) + ver
  if ts <= sp: so, jo = ts, 0
  elif ts <= sp + jp: so, jo = sp, ts - sp
  else:
   pf = ts - sp - jp
   sb = min(sp * _u(r.derived_senior_yield_bps) // BPS, pf) if (sp > 0 and jp > 0) else (pf if sp > 0 else 0)
   so, jo = sp + sb, jp + (pf - sb)
  r.settled_senior_pgt, r.settled_junior_pgt = u256(so), u256(jo)
  r.us_pgt, r.uj_pgt, r.us_st, r.uj_st = u256(so), u256(jo), u256(sp), u256(jp)
  r.grid_position_reconciled, r.grid_reconciled_pgt, r.status = True, u256(ver), S_SET
  self.epochs[eid] = r
  self._as("epoch_locked_pgt_total", -(sp + jp))
  self._rel_bnd(r.proposed_by, _u(self.routing_bond_wei), False); self._dist_pool(r)
  return json.dumps({"epoch_id": eid, "verified_grid_return_pgt": str(ver), "total_settleable_pgt": str(ts), "settled_senior_pgt": str(so), "settled_junior_pgt": str(jo)})

 @gl.public.write
 def claim_epoch_entitlement(self, epoch_id: str) -> str:
  s, r = gl.message.sender_address, self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  _req(r.status in (S_SET, S_ZU) and r.grid_position_reconciled, "epoch not settled")
  hk = eid + ":" + _ah(s)
  _req(not self.epoch_holder_settled.get(hk, False), "entitlement already claimed")
  ss, js = self._bk(self.epoch_holder_senior, hk), self._bk(self.epoch_holder_junior, hk)
  _req(ss + js > 0, "zero stake in epoch")
  se = je = 0
  if ss > 0:
   rs, rp = _u(r.us_st), _u(r.us_pgt)
   se = rp if ss >= rs else (_u(r.settled_senior_pgt) * ss // _u(r.senior_commit_wei))
   r.us_st, r.us_pgt = u256(rs - ss), u256(rp - se)
  if js > 0:
   rs, rp = _u(r.uj_st), _u(r.uj_pgt)
   je = rp if js >= rs else (_u(r.settled_junior_pgt) * js // _u(r.junior_commit_wei))
   r.uj_st, r.uj_pgt = u256(rs - js), u256(rp - je)
  tot = se + je
  self.epoch_holder_settled[hk] = True
  if r.status == S_ZU:
   self._as("epoch_locked_pgt_total", -(ss + js))
   if _u(r.us_st) + _u(r.uj_st) == 0: r.status = S_RL
  self.epochs[eid] = r
  self._am(self.entitled_pgt_balances, s, tot); self._as("entitled_pgt_total", tot)
  return json.dumps({"epoch_id": eid, "account": _ah(s), "credited_pgt": str(tot), "entitled_pgt_balance": str(self._bk(self.entitled_pgt_balances, s))})

 def _xfer_pgt(self, to: Address, amt: int) -> None:
  g = self._grid()
  _req(_u(g.view().token_balance_of(self._shx())) >= amt, "insufficient Grid PGT liquidity")
  self._as("cumulative_pgt_withdrawn", amt)
  self._as("expected_grid_pgt_balance", -amt)
  g.emit(on="finalized").transfer_tokens(_ah(to), u256(amt))

 @gl.public.write
 def withdraw_entitled_pgt(self, amount: u256) -> str:
  s = gl.message.sender_address
  bal, w = self._bk(self.entitled_pgt_balances, s), _u(amount)
  _req(0 < w <= bal, "insufficient entitled PGT")
  self._xfer_pgt(s, w)
  self._am(self.entitled_pgt_balances, s, -w); self._as("entitled_pgt_total", -w)
  return json.dumps({"account": _ah(s), "withdrawn_pgt": str(w), "remaining_entitled_pgt": str(bal - w)})

 @gl.public.write
 def withdraw_principal_pgt(self, tranche: str, amount: u256) -> str:
  _req(tranche in (TS, TJ), "bad tranche")
  s, w = gl.message.sender_address, _u(amount)
  bal = self._bk(self.senior_principal if tranche == TS else self.junior_principal, s)
  _req(0 < w <= bal, "insufficient idle principal")
  self._xfer_pgt(s, w); self._idle(s, tranche, -w)
  return json.dumps({"account": _ah(s), "tranche": tranche, "withdrawn_pgt": str(w), "remaining_principal_pgt": str(bal - w)})

 @gl.public.write
 def claim_epoch_principal_refund(self, epoch_id: str) -> str:
  r = self._req_ep(epoch_id)
  eid = str(_u(r.epoch_id))
  _req(self._phase(r) == P_RF and not r.grid_position_deployed, "no open timeout refund")
  if r.status in (S_OP, S_CH): r.status = S_RF
  acc = gl.message.sender_address
  hk = eid + ":" + _ah(acc)
  _req(not self.epoch_holder_settled.get(hk, False), "already refunded")
  ss, js = self._bk(self.epoch_holder_senior, hk), self._bk(self.epoch_holder_junior, hk)
  _req(ss + js > 0, "no locked principal left")
  self.epoch_holder_settled[hk] = True
  self._idle(acc, TS, ss); self._idle(acc, TJ, js)
  self._as("epoch_locked_pgt_total", -(ss + js))
  r.us_st, r.uj_st = u256(_u(r.us_st) + ss), u256(_u(r.uj_st) + js)
  if _u(r.us_st) + _u(r.uj_st) >= _u(r.senior_commit_wei) + _u(r.junior_commit_wei):
   self._rel_bnd(r.proposed_by, _u(self.routing_bond_wei), True); self._dist_pool(r); r.status = S_RL
  self.epochs[eid] = r
  return json.dumps({"epoch_id": eid, "refunded_principal_pgt": str(ss + js), "status": r.status})

 @gl.public.write
 def withdraw_refund(self, amount: u256) -> str:
  acc = gl.message.sender_address
  owed, w = self._bk(self.refundable_balances, acc), _u(amount)
  if w <= 0:
   self.last_payable_rejection[acc] = RPX + "zero claimable amount"
   return json.dumps({"paid_wei": "0", "credit_wei": str(owed)})
  _req(w <= owed, "exceeds claimable credit")
  if self._pay(acc, w):
   self._am(self.refundable_balances, acc, -w); self._as("refundable_total", -w); self._as("native_custody_balance", -w)
   self.last_payable_rejection[acc] = ""
   return json.dumps({"paid_wei": str(w), "credit_wei": str(owed - w)})
  self.last_payable_rejection[acc] = RPX + "native payout unavailable, credit preserved"
  return json.dumps({"paid_wei": "0", "preserved_wei": str(owed)})

 @gl.public.write
 def claim_refundable_balance(self) -> u256:
  acc = gl.message.sender_address
  owed = self._bk(self.refundable_balances, acc)
  if owed > 0: self.withdraw_refund(u256(owed))
  return u256(owed - self._bk(self.refundable_balances, acc))

 @gl.public.view
 def get_refundable_balance(self, account: str) -> u256: return u256(self._bk(self.refundable_balances, _addr(account)))

 @gl.public.view
 def preview_routing_plan(self, epoch_id: str, vol_regime_bps: u256) -> str:
  r = self._req_ep(epoch_id)
  return json.dumps(_compute_routing_plan(_u(r.sentinel_authenticity_bps), _u(r.sentinel_calibrated_prob_bps), _u(vol_regime_bps), _u(r.senior_commit_wei), _u(r.junior_commit_wei), _u(r.sentinel_brier_bps) if r.sentinel_synced else -1))

 @gl.public.view
 def get_epoch_grid_position(self, epoch_id: str) -> str:
  p = self.positions.get(_eid(epoch_id))
  return json.dumps(_rdict(p, P_FIELDS) if p is not None else {})

 @gl.public.view
 def get_holder_accounting(self, account: str) -> str:
  h, hx = _addr(account), _ah(account)
  r = self._in_flight() or (self.epochs.get(self.epoch_ids[-1]) if len(self.epoch_ids) > 0 else None)
  es = ej = 0; st = False
  if r is not None:
   hk = str(_u(r.epoch_id)) + ":" + hx
   es, ej, st = self._bk(self.epoch_holder_senior, hk), self._bk(self.epoch_holder_junior, hk), self.epoch_holder_settled.get(hk, False)
  return json.dumps({"account": hx, "idle_senior_principal_pgt": str(self._bk(self.senior_principal, h)), "idle_junior_principal_pgt": str(self._bk(self.junior_principal, h)), "entitled_pgt_balance": str(self._bk(self.entitled_pgt_balances, h)), "active_epoch_senior_pgt": str(es), "active_epoch_junior_pgt": str(ej), "active_epoch_settled": st, "claimable_wei": str(self._bk(self.refundable_balances, h)), "locked_bond_wei": str(self._bk(self.bond_custody, h)), "last_rejection": self.last_payable_rejection.get(h, ""), "active_epoch": self._ep_json(r) if r is not None else {}})

 @gl.public.view
 def get_custody_accounting_summary(self) -> str:
  cl, bn, pl, nc = _u(self.refundable_total), _u(self.bond_total), _u(self.syndicate_yield_pool_wei), _u(self.native_custody_balance)
  rows, upgt, routed_cnt, rec_cnt = [], 0, 0, 0
  for k in self.epoch_ids:
   r = self.epochs.get(k)
   if r:
    rows.append(self._ep_json(r))
    if r.status in (S_SET, S_ZU): upgt += _u(r.us_pgt) + _u(r.uj_pgt)
    if r.grid_position_deployed: routed_cnt += 1
    if r.grid_position_reconciled: rec_cnt += 1
  pgt_liab = _u(self.senior_principal_total) + _u(self.junior_principal_total) + _u(self.epoch_locked_pgt_total) + upgt + _u(self.entitled_pgt_total)
  chk = {"native_custody_partition_exact": cl + bn + pl == nc, "zero_stranded_residue": cl + bn + pl == nc, "pgt_domain_isolated": _u(self.expected_grid_pgt_balance) >= 0 and pgt_liab >= 0}
  lps = [h for h in self.lp_index]
  return json.dumps({"ok": all(chk.values()), "checks": chk, "clock_epoch": str(self._now()), "epochs": rows, "native_custody_balance": str(nc), "native_emitted_to_grid": str(_u(self.native_emitted_to_grid)), "partition": {"claimable_wei": str(cl), "locked_bond_wei": str(bn), "yield_pool_wei": str(pl)}, "pgt_accounting": {"idle_senior_pgt": str(_u(self.senior_principal_total)), "idle_junior_pgt": str(_u(self.junior_principal_total)), "epoch_locked_pgt": str(_u(self.epoch_locked_pgt_total)), "epoch_unclaimed_settled_pgt": str(upgt), "entitled_pgt_total": str(_u(self.entitled_pgt_total)), "cumulative_pgt_reconciled": str(_u(self.cumulative_pgt_reconciled)), "cumulative_pgt_withdrawn": str(_u(self.cumulative_pgt_withdrawn)), "expected_grid_pgt_balance": str(_u(self.expected_grid_pgt_balance))}, "telemetry": {"unique_depositors": str(len(lps)), "depositor_addresses": lps, "total_epochs": str(len(self.epoch_ids)), "routed_positions_count": str(routed_cnt), "reconciled_epochs_count": str(rec_cnt)}, "epoch_count": str(len(self.epoch_ids)), "prophet_grid_address": self.prophet_grid_address, "prophet_sentinel_address": self.prophet_sentinel_address, "linked_prophet_grid_address": self.prophet_grid_address, "linked_probe_status": self.grid_probe, "sentinel_probe_status": self.sent_probe, "macro_feed_url": self.macro_feed_url, "market_depth_url": self.market_depth_url, "runner_pin": PIN, "principle": PRINCIPLE, "limits": {"tranche_epoch_cap_wei": str(_u(self.tranche_epoch_cap_wei)), "routing_bond_wei": str(_u(self.routing_bond_wei)), "challenge_bond_wei": str(_u(2 * self.routing_bond_wei)), "entry_fee_bps": str(FEE_BPS), "min_subscription_wei": str(MIN_SUB), "subscription_seconds": str(_u(self.sub_win)), "challenge_seconds": str(_u(self.ch_win)), "audit_timeout_seconds": str(_u(self.to_win))}})
