#!/usr/bin/env python3
"""Deploy ProphetSyndicate Milestone v2 to GenLayer Studionet and execute a full
3-contract live lifecycle with ProphetSentinel (v2) and ProphetGrid (v1).

Run with the isolated genlayer-py==0.19.2 environment:
    .venv-deploy/bin/python scripts/deploy_studionet.py
    .venv-deploy/bin/python scripts/deploy_studionet.py --status
    .venv-deploy/bin/python scripts/deploy_studionet.py --evidence-only
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from web3 import Web3

from genlayer_py import create_account, create_client, studionet

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "prophet_syndicate.py"
EVIDENCE_DIR = ROOT / "evidence"
CHECKPOINT = EVIDENCE_DIR / "_checkpoint.json"
EVIDENCE_FILE = EVIDENCE_DIR / "studionet_deployment.json"

RPC_URL = "https://studio.genlayer.com/api"
CHAIN_ID = 61999
EXPLORER = "https://explorer-studio.genlayer.com"
RAW_CONTRACT_URL = "https://raw.githubusercontent.com/hoveiser/prophet-syndicate/main/contracts/prophet_syndicate.py"

MACRO_FEED_URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX"
MARKET_DEPTH_URL = "https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json"

GEN = 10 ** 18
UNIT = 10 ** 15
BOND = 10 ** 16
TRANCHE_CAP = 40 * GEN
SUBSCRIPTION_WINDOW = 120
CHALLENGE_WINDOW = 60
AUDIT_TIMEOUT = 300
DEEP_REFERENCE = 10 ** 6

PROPHET_GRID_ADDRESS = "0x31C53838fF49168128D772625e34d3D2F7e11116"
PROPHET_SENTINEL_ADDRESS = "0x3a4Ba933601c6DAd4B69ad5Ca6a18e19e0cfC468"
RUNNER_PIN = "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6"

TERMINAL_STATUSES = {"FINALIZED", "CANCELED", "UNDETERMINED"}
POLITE_DELAY = 2.0


def log(msg: str) -> None:
    stamp = datetime.now().strftime("%H:%M:%S")
    line = "[%s] %s" % (stamp, msg)
    print(line, flush=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    with (EVIDENCE_DIR / "_run.log").open("a", encoding="utf-8") as h:
        h.write(line + "\n")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def retryable(exc: Exception) -> bool:
    t = str(exc).lower()
    return any(m in t for m in ("429", "rate limit", "timeout", "timed out", "connection", "temporarily", "502", "503", "504", "reset", "eof"))


def with_retries(fn, label: str, attempts: int = 8, base_delay: float = 4.0):
    last = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if not retryable(exc) or i == attempts:
                raise
            log("retry %d/%d %s: %s" % (i, attempts - 1, label, str(exc)[:110]))
            time.sleep(base_delay * i)
    raise RuntimeError("%s failed: %s" % (label, last))


def derive_key(master: str, index: int) -> str:
    seed = "prophet-syndicate-burner-v1:%d:%s" % (index, master.lower())
    return "0x%064x" % int.from_bytes(Web3.keccak(text=seed), "big")


def leader_execution(receipt: dict) -> str | None:
    consensus = receipt.get("consensus_data") or {}
    leader = consensus.get("leader_receipt") or []
    if isinstance(leader, dict):
        leader = [leader]
    for item in leader:
        if isinstance(item, dict) and item.get("execution_result"):
            return item.get("execution_result")
    for v in consensus.get("validators") or []:
        if isinstance(v, dict) and v.get("mode") == "leader" and v.get("execution_result"):
            return v.get("execution_result")
    return None


def vote_summary(receipt: dict) -> dict:
    votes = ((receipt.get("consensus_data") or {}).get("votes")) or {}
    vals = [str(v).lower() for v in votes.values()]
    return {"agree": vals.count("agree"), "disagree": vals.count("disagree"), "total": len(vals)}


def decode_code(raw_val) -> tuple[int, str]:
    text = str(raw_val or "").strip()
    if text.startswith("0x"):
        raw = normalize_lf(bytes.fromhex(text[2:]))
    else:
        try:
            raw = normalize_lf(base64.b64decode(text, validate=True))
        except Exception:
            raw = normalize_lf(text.encode("utf-8"))
    return len(raw), sha256_hex(raw)


class Runner:
    def __init__(self, master_key: str):
        self.main = create_account(master_key)
        self.client = create_client(chain=studionet, account=self.main)
        self.w3 = Web3(Web3.HTTPProvider(RPC_URL))
        self.checkpoint = load_json(CHECKPOINT, {})
        self.checkpoint.setdefault("steps", {})
        self.checkpoint.setdefault("transactions", [])
        self.checkpoint.setdefault("failures", [])
        self.burners = {
            name: create_account(derive_key(master_key, idx))
            for idx, name in enumerate(("alice", "bob", "carol"), start=1)
        }
        self.address = self.checkpoint.get("contract_address")

    def wait_final(self, tx_hash: str, timeout: int = 2400) -> dict:
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            try:
                rc = self.client.get_transaction(tx_hash)
            except Exception as exc:  # noqa: BLE001
                if retryable(exc):
                    time.sleep(6)
                    continue
                raise
            st = str(rc.get("status_name") or (rc.get("lifecycle") or {}).get("state") or "").upper()
            if st != last:
                log("  tx %s..%s -> %s" % (tx_hash[:12], tx_hash[-6:], st))
            last = st or last
            if st in TERMINAL_STATUSES:
                return rc
            time.sleep(5)
        raise RuntimeError("tx %s never finalized (%s)" % (tx_hash, last))

    def summarize(self, target: str, tx_hash: str, rc: dict, fn: str, acct: str) -> dict:
        votes = vote_summary(rc)
        st = str(rc.get("status_name") or (rc.get("lifecycle") or {}).get("state") or "").upper()
        ex = leader_execution(rc) or ("ERROR" if "ERROR" in str(rc.get("txExecutionResultName") or "") else "SUCCESS")
        return {
            "target": target,
            "tx_hash": tx_hash,
            "function": fn,
            "account": acct,
            "status": st,
            "result": rc.get("result_name"),
            "execution": ex,
            "votes_agree": votes["agree"],
            "votes_disagree": votes["disagree"],
            "votes_total": votes["total"],
            "explorer": "%s/transactions/%s" % (EXPLORER, tx_hash),
            "recorded_at": now_iso(),
        }

    def record(self, key: str, entry: dict) -> dict:
        self.checkpoint["steps"][key] = entry
        self.checkpoint["transactions"].append(dict(entry, step=key))
        save_json(CHECKPOINT, self.checkpoint)
        return entry

    def _fees_for(self, target: str, fn: str, signer, args: list, value: int):
        try:
            est = self.client.estimate_transaction_fees_for_write(
                address=target, function_name=fn, account=signer, args=args, value=value
            )
            fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
            if est.get("messageAllocations"):
                fees["messageAllocations"] = est["messageAllocations"]
            return fees
        except Exception as exc:  # noqa: BLE001
            log("  fee estimate note (%s): %s" % (fn, str(exc)[:120]))
            time.sleep(6)
            try:
                est = self.client.estimate_transaction_fees_for_write(
                    address=target, function_name=fn, account=signer, args=args, value=value
                )
                fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
                if est.get("messageAllocations"):
                    fees["messageAllocations"] = est["messageAllocations"]
                return fees
            except Exception:
                est = self.client.estimate_transaction_fees()
                return {"distribution": est["distribution"], "feeValue": est["feeValue"]}

    def write_to(
        self,
        key: str,
        target: str,
        fn: str,
        args: list | None = None,
        account=None,
        value: int = 0,
        attempts: int = 2,
        expect_execution: str = "SUCCESS",
    ) -> dict:
        if key in self.checkpoint["steps"]:
            e = self.checkpoint["steps"][key]
            log("skip %s (%s)" % (key, str(e.get("tx_hash", ""))[:18]))
            return e
        signer = account or self.main
        a = args or []
        for att in range(1, attempts + 1):
            fees = self._fees_for(target, fn, signer, a, value)
            log("write %s -> %s.%s val=%d as %s (att %d/%d)" % (key, target[:10], fn, value, signer.address[:10], att, attempts))
            tx_hash = with_retries(
                lambda: self.client.write_contract(
                    address=target, function_name=fn, account=signer, args=a, value=value, fees=fees
                ),
                "submit " + key,
            )
            rc = self.wait_final(tx_hash)
            entry = self.summarize(target, tx_hash, rc, fn, signer.address)
            if entry["status"] == "FINALIZED" and entry["execution"] == expect_execution:
                self.record(key, entry)
                time.sleep(POLITE_DELAY)
                return entry
            self.checkpoint["failures"].append(dict(entry, step=key, attempt=att))
            save_json(CHECKPOINT, self.checkpoint)
            log("  not accepted: status=%s result=%s exec=%s" % (entry["status"], entry["result"], entry["execution"]))
            if att < attempts:
                time.sleep(15)
        raise RuntimeError("%s failed after %d attempts" % (key, attempts))

    def write(self, key: str, fn: str, args: list | None = None, account=None, value: int = 0, attempts: int = 2) -> dict:
        return self.write_to(key, self.address, fn, args=args, account=account, value=value, attempts=attempts)

    def read(self, target: str, fn: str, args: list | None = None):
        val = with_retries(lambda: self.client.read_contract(address=target, function_name=fn, args=args or []), "read " + fn)
        if isinstance(val, bytes):
            val = val.decode("utf-8")
        return val

    def read_json(self, target: str, fn: str, args: list | None = None) -> dict:
        val = self.read(target, fn, args)
        return json.loads(val) if isinstance(val, str) else val

    def syn_summary(self) -> dict:
        return self.read_json(self.address, "get_custody_accounting_summary")

    def syn_holder(self, addr: str) -> dict:
        return self.read_json(self.address, "get_holder_accounting", [addr])

    def epoch_state(self, eid: int) -> dict:
        for row in self.syn_summary()["epochs"]:
            if int(row["epoch_id"]) == eid:
                return row
        raise RuntimeError("epoch %d missing" % eid)

    def wait_until(self, epoch_seconds: int, label: str) -> None:
        sleep_for = max(0, epoch_seconds - int(time.time())) + 15
        log("waiting %ds for %s" % (sleep_for, label))
        time.sleep(sleep_for)

    def wait_grid_balance(self, addr: str, minimum: int, label: str, timeout: int = 360) -> int:
        deadline = time.time() + timeout
        bal = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [addr]))
        while bal < minimum and time.time() < deadline:
            time.sleep(8)
            bal = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [addr]))
        log("grid pgt balance(%s) = %d (%s)" % (addr[:10], bal, label))
        if bal < minimum:
            raise RuntimeError("timed out waiting for Grid PGT >= %d (%s)" % (minimum, label))
        return bal

    def wait_native_balance(self, account, minimum: int, label: str, timeout: int = 300) -> int:
        deadline = time.time() + timeout
        bal = int(self.w3.eth.get_balance(account.address))
        while bal < minimum and time.time() < deadline:
            time.sleep(6)
            bal = int(self.w3.eth.get_balance(account.address))
        log("native balance %s = %.6f GEN (%s)" % (account.address[:10], bal / GEN, label))
        return bal

    def ensure_deployed(self) -> str:
        if self.address:
            try:
                s = self.syn_summary()
                log("reusing deployment %s (%s epochs)" % (self.address, s["epoch_count"]))
                return self.address
            except Exception as exc:  # noqa: BLE001
                log("checkpoint unusable: %s" % str(exc)[:100])
        code = CONTRACT.read_text(encoding="utf-8")
        log("deploying Milestone v2 ProphetSyndicate to Studionet")
        est = None
        try:
            est = self.client.estimate_transaction_fees()
        except Exception:
            est = None
        fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]} if est else None
        tx_hash = with_retries(
            lambda: self.client.deploy_contract(
                code=code,
                account=self.main,
                args=[
                    PROPHET_GRID_ADDRESS,
                    MACRO_FEED_URL,
                    MARKET_DEPTH_URL,
                    TRANCHE_CAP,
                    BOND,
                    SUBSCRIPTION_WINDOW,
                    CHALLENGE_WINDOW,
                    AUDIT_TIMEOUT,
                    PROPHET_SENTINEL_ADDRESS,
                ],
                fees=fees,
            ),
            "deploy",
        )
        log("submitted deploy tx: %s" % tx_hash)
        rc = self.wait_final(tx_hash)
        addr = rc.get("data", {}).get("contract_address") or (rc.get("tx_data_decoded") or {}).get("contract_address")
        if not addr:
            for item in (rc.get("consensus_data") or {}).get("leader_receipt") or []:
                if isinstance(item, dict) and item.get("contract_address"):
                    addr = item["contract_address"]
                    break
        if not addr:
            raise RuntimeError("could not extract deployed address from receipt")
        self.address = addr
        self.checkpoint["contract_address"] = addr
        entry = self.summarize(addr, tx_hash, rc, "__deploy__", self.main.address)
        entry["contract_address"] = addr
        self.record("deploy", entry)
        log("deployed at %s" % addr)
        return addr

    def fund_burners(self) -> None:
        targets = {"alice": 3 * GEN, "bob": 2 * GEN, "carol": 1 * GEN}
        for idx, (name, account) in enumerate(self.burners.items(), start=1):
            cur = int(self.w3.eth.get_balance(account.address))
            need = targets[name]
            key = "fund:" + name
            if cur >= need:
                if key not in self.checkpoint["steps"]:
                    self.record(key, {"tx_hash": None, "account": account.address, "balance_wei": str(cur), "recorded_at": now_iso()})
                continue
            send_amt = (need + GEN // 2) - cur
            nonce = self.w3.eth.get_transaction_count(self.main.address)
            fee = self.w3.eth.gas_price
            tx = {
                "nonce": nonce, "to": account.address, "value": send_amt, "gas": 21000,
                "maxFeePerGas": fee, "maxPriorityFeePerGas": fee, "chainId": CHAIN_ID, "type": 2,
            }
            raw = self.main.sign_transaction(tx).raw_transaction
            hex_raw = raw.hex() if isinstance(raw, str) else "0x" + bytes(raw).hex()
            res = with_retries(lambda: self.client.provider.make_request("eth_sendRawTransaction", [hex_raw]), "fund " + name)
            self.wait_native_balance(account, need, "funded " + name)
            self.record("fund_topup:%s:%d" % (name, int(time.time())), {"tx_hash": res.get("result") if isinstance(res, dict) else None, "account": account.address, "balance_wei": str(self.w3.eth.get_balance(account.address)), "recorded_at": now_iso()})

    def setup_grid_and_sentinel(self) -> tuple[str, str]:
        if "eco:ready" in self.checkpoint["steps"]:
            info = self.checkpoint["steps"]["eco:ready"]
            return info["market_id"], info["round_id"]

        if "eco:market" not in self.checkpoint["steps"]:
            before_count = int(self.read(PROPHET_GRID_ADDRESS, "get_market_count"))
            self.write_to(
                "eco:market",
                PROPHET_GRID_ADDRESS,
                "create_market",
                args=[
                    "Does the Federal Reserve System provide the nation with a safe, flexible, and stable monetary and financial system?",
                    "MACRO",
                    "https://www.federalreserve.gov/monetarypolicy.htm",
                    "https://www.worldbank.org/en/news",
                    "Resolved strictly according to official Federal Reserve Board public statements. 10000 if confirmed else 0.",
                    5000,
                    1000,
                    2100,
                    60,
                    900,
                ],
                account=self.main,
            )
            market_id = str(int(self.read(PROPHET_GRID_ADDRESS, "get_market_count")))
            if int(market_id) <= before_count:
                raise RuntimeError("market creation failed")
            self.checkpoint["market_id"] = market_id
            save_json(CHECKPOINT, self.checkpoint)
        else:
            market_id = self.checkpoint["market_id"]
        log("using ProphetGrid market_id=%s" % market_id)

        # Opposing NO stake by carol so YES side wins profit!
        self.write_to(
            "eco:counter_stake",
            PROPHET_GRID_ADDRESS,
            "acquire_outcome_shares_payable",
            args=[market_id, "NO"],
            account=self.burners["carol"],
            value=2 * 10 ** 17,  # 0.2 GEN opposing liquidity
        )

        if "eco:round" not in self.checkpoint["steps"]:
            before_rounds = int(self.read_json(PROPHET_SENTINEL_ADDRESS, "get_observatory", [0, 20])["round_count"])
            self.write_to(
                "eco:round",
                PROPHET_SENTINEL_ADDRESS,
                "create_forecaster_round",
                args=[market_id, 600, 600, 10 ** 16],
                account=self.main,
            )
            obs = self.read_json(PROPHET_SENTINEL_ADDRESS, "get_observatory", [0, 20])
            round_id = str(int(obs["round_count"]))
            if int(round_id) <= before_rounds:
                raise RuntimeError("sentinel round creation failed")
            self.checkpoint["round_id"] = round_id
            save_json(CHECKPOINT, self.checkpoint)
        else:
            round_id = self.checkpoint["round_id"]
        log("using ProphetSentinel round_id=%s for market_id=%s" % (round_id, market_id))

        self.write_to(
            "eco:bounty",
            PROPHET_SENTINEL_ADDRESS,
            "fund_signal_bounty_payable",
            args=[round_id, 10 ** 16],
            account=self.main,
            value=2 * 10 ** 16,
        )
        self.write_to(
            "eco:forecaster",
            PROPHET_SENTINEL_ADDRESS,
            "register_forecaster_signal_payable",
            args=[round_id, 8000, "https://www.federalreserve.gov/monetarypolicy.htm"],
            account=self.burners["alice"],
            value=10 ** 16,
        )
        self.record("eco:ready", {"tx_hash": None, "market_id": market_id, "round_id": round_id, "recorded_at": now_iso()})
        return market_id, round_id

    def run_partial_principal_proof(self) -> None:
        if "partial:w3" in self.checkpoint["steps"]:
            return
        alice = self.burners["alice"]
        grid_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
        self.write("partial:dep", "deposit_principal_payable", ["SENIOR"], account=alice, value=100 * UNIT)
        self.wait_grid_balance(self.address, grid_before + 100 * UNIT, "idle deposit mint")
        b0 = int(self.syn_holder(alice.address)["idle_senior_principal_pgt"])
        if b0 != 100 * UNIT:
            raise RuntimeError("unexpected idle senior principal: %d" % b0)

        self.write("partial:w1", "withdraw_principal_pgt", ["SENIOR", 30 * UNIT], account=alice)
        b1 = int(self.syn_holder(alice.address)["idle_senior_principal_pgt"])
        if b1 != 70 * UNIT:
            raise RuntimeError("partial w1 expected 70*UNIT, got %d" % b1)

        self.write("partial:w2", "withdraw_principal_pgt", ["SENIOR", 40 * UNIT], account=alice)
        b2 = int(self.syn_holder(alice.address)["idle_senior_principal_pgt"])
        if b2 != 30 * UNIT:
            raise RuntimeError("partial w2 expected 30*UNIT, got %d" % b2)

        self.write("partial:w3", "withdraw_principal_pgt", ["SENIOR", 30 * UNIT], account=alice)
        b3 = int(self.syn_holder(alice.address)["idle_senior_principal_pgt"])
        if b3 != 0:
            raise RuntimeError("partial w3 expected 0, got %d" % b3)
        self.checkpoint["partial_principal_proof"] = {"deposited": str(100 * UNIT), "after_30": str(b1), "after_40": str(b2), "after_final_30": str(b3)}
        save_json(CHECKPOINT, self.checkpoint)

    def run_softfail_eoa_proof(self, market_id: str) -> None:
        if "refund:withdraw" in self.checkpoint["steps"]:
            return
        bob = self.burners["bob"]
        short_bond = 9 * 10 ** 15  # 0.009 GEN < 0.01 GEN BOND -> soft fails & nets positive after tx fees
        self.write("softfail:bond", "propose_routing_epoch_payable", [DEEP_REFERENCE, market_id], account=bob, value=short_bond)
        credit = int(self.syn_holder(bob.address)["claimable_wei"])
        if credit != short_bond:
            raise RuntimeError("expected %d claimable on bob, got %d" % (short_bond, credit))
        before = int(self.w3.eth.get_balance(bob.address))
        self.write("refund:withdraw", "withdraw_refund", [credit], account=bob)
        after = self.wait_native_balance(bob, before + 10 ** 14, "bob EOA native increment after withdraw_refund")
        self.checkpoint["refund_proof"] = {
            "claimable_wei": str(credit),
            "balance_before_wei": str(before),
            "balance_after_wei": str(after),
            "net_increase_wei": str(after - before),
            "verified_eoa_increase": after > before,
        }
        save_json(CHECKPOINT, self.checkpoint)

    def run(self) -> None:
        self.ensure_deployed()
        self.fund_burners()
        alice, bob, carol = self.burners["alice"], self.burners["bob"], self.burners["carol"]

        market_id, round_id = self.setup_grid_and_sentinel()
        self.run_partial_principal_proof()
        self.run_softfail_eoa_proof(market_id)

        # Wait for Sentinel round forecast_lock_epoch, then audit swarm!
        rnd = self.read_json(PROPHET_SENTINEL_ADDRESS, "get_round", [round_id])
        if rnd["status"] == "OPEN":
            self.wait_until(int(rnd["forecast_lock_epoch"]), "ProphetSentinel forecast lock")
            self.write_to("eco:audit", PROPHET_SENTINEL_ADDRESS, "audit_forecaster_swarm", args=[round_id], account=self.main, attempts=3)

        # Open & route Epoch 1 if not yet routed
        if "epoch1:route" not in self.checkpoint["steps"]:
            self.write("epoch1:propose", "propose_routing_epoch_payable", [DEEP_REFERENCE, market_id], account=self.main, value=BOND)
            grid_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
            self.write("epoch1:sub_senior", "subscribe_senior_tranche_payable", [], account=alice, value=15 * 10 ** 17)  # 1.5 GEN
            self.write("epoch1:sub_junior", "subscribe_junior_tranche_payable", [], account=bob, value=10 * 10 ** 17)   # 1.0 GEN
            self.write("epoch1:sentinel", "sync_sentinel_signal", ["1", round_id], account=self.main)

            ep1 = self.epoch_state(1)
            expected_net = int(ep1["senior_commit_wei"]) + int(ep1["junior_commit_wei"])
            self.wait_until(int(ep1["subscription_close_epoch"]), "Epoch 1 subscription close")
            self.wait_grid_balance(self.address, grid_before + expected_net, "Epoch 1 Grid PGT backing")

            self.write("epoch1:route", "execute_epoch_routing", ["1"], account=self.main, attempts=3)
            ep1 = self.epoch_state(1)
            log("Epoch 1 routed: mode=%s side=%s alloc_bps=%s deployed=%s" % (ep1["routing_mode"], ep1["routed_side"], ep1["allocation_bps"], ep1["derived_active_deployment_amount"]))

            deadline = time.time() + 300
            while time.time() < deadline:
                pv = self.read_json(PROPHET_GRID_ADDRESS, "preview_payout", [market_id, self.address])
                if int(pv.get("yes_shares", 0)) > 0:
                    break
                time.sleep(8)

        # Close Epoch 1 cleanly via Market #20 refund timeout so 0 locked PGT remains
        if "epoch1:pgt_bob" not in self.checkpoint["steps"]:
            if "epoch1:reconcile" not in self.checkpoint["steps"]:
                mkt1 = self.read_json(PROPHET_GRID_ADDRESS, "get_market", [market_id])
                if not mkt1.get("can_refund") and mkt1.get("status") == "OPEN":
                    self.wait_until(int(mkt1["resolution_timeout_epoch"]), "ProphetGrid Market #20 refund timeout")
                grid_pre_claim1 = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
                self.write("epoch1:initiate_claim", "initiate_grid_claim", ["1"], account=self.main)
                deadline = time.time() + 300
                while time.time() < deadline:
                    cur_g = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
                    pv = self.read_json(PROPHET_GRID_ADDRESS, "preview_payout", [market_id, self.address])
                    if cur_g > grid_pre_claim1 and int(pv.get("yes_shares", 0)) == 0:
                        break
                    time.sleep(8)
                self.write("epoch1:reconcile", "reconcile_grid_settlement", ["1"], account=self.main)
            self.write("epoch1:claim_alice", "claim_epoch_entitlement", ["1"], account=alice)
            self.write("epoch1:claim_bob", "claim_epoch_entitlement", ["1"], account=bob)
            a1 = int(self.syn_holder(alice.address)["entitled_pgt_balance"])
            b1 = int(self.syn_holder(bob.address)["entitled_pgt_balance"])
            a1_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [alice.address]))
            b1_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [bob.address]))
            if a1 > 0:
                self.write("epoch1:pgt_alice", "withdraw_entitled_pgt", [a1], account=alice)
                self.wait_grid_balance(alice.address, a1_before + a1, "Alice Epoch 1 Grid PGT refund")
            if b1 > 0:
                self.write("epoch1:pgt_bob", "withdraw_entitled_pgt", [b1], account=bob)
                self.wait_grid_balance(bob.address, b1_before + b1, "Bob Epoch 1 Grid PGT refund")

        # Ensure signers have plenty of native GEN before Epoch 2
        self.fund_burners()

        # Setup Epoch 2 on proven EIP-4844 ProphetGrid Market + ProphetSentinel Round
        if "eco2:ready" in self.checkpoint["steps"]:
            info2 = self.checkpoint["steps"]["eco2:ready"]
            m2_id, r2_id = info2["market_id"], info2["round_id"]
        else:
            if "eco2:market" not in self.checkpoint["steps"]:
                before2 = int(self.read(PROPHET_GRID_ADDRESS, "get_market_count"))
                self.write_to(
                    "eco2:market",
                    PROPHET_GRID_ADDRESS,
                    "create_market",
                    args=[
                        "Does the EIP-4844 blob target sit at or above 2500 basis points of the per-block blob maximum?",
                        "TECH",
                        "https://github.com/ethereum/EIPS/blob/master/EIPS/eip-4844.md",
                        "https://raw.githubusercontent.com/ethereum/EIPS/master/EIPS/eip-4844.md",
                        "Report the blob target divided by the per-block blob maximum as an integer from 0 to 10000 basis points, so a target of 3 with a maximum of 6 is reported as 5000. Take the numbers only from the documents. Resolve YES when the print is at or above the strike plus the corridor, NO when it is below the strike minus the corridor, and refund when the documents contradict each other.",
                        2500,
                        1000,
                        2100,
                        60,
                        900,
                    ],
                    account=self.main,
                )
                m2_id = str(int(self.read(PROPHET_GRID_ADDRESS, "get_market_count")))
                if int(m2_id) <= before2:
                    raise RuntimeError("market 2 creation failed")
                self.checkpoint["market2_id"] = m2_id
                save_json(CHECKPOINT, self.checkpoint)
            else:
                m2_id = self.checkpoint["market2_id"]
            log("using ProphetGrid winning market_id=%s" % m2_id)

            self.write_to(
                "eco2:counter_stake",
                PROPHET_GRID_ADDRESS,
                "acquire_outcome_shares_payable",
                args=[m2_id, "NO"],
                account=carol,
                value=2 * 10 ** 17,
            )

            if "eco2:round" not in self.checkpoint["steps"]:
                before_r2 = int(self.read_json(PROPHET_SENTINEL_ADDRESS, "get_observatory", [0, 20])["round_count"])
                self.write_to(
                    "eco2:round",
                    PROPHET_SENTINEL_ADDRESS,
                    "create_forecaster_round",
                    args=[m2_id, 600, 600, 10 ** 16],
                    account=self.main,
                )
                obs2 = self.read_json(PROPHET_SENTINEL_ADDRESS, "get_observatory", [0, 20])
                r2_id = str(int(obs2["round_count"]))
                if int(r2_id) <= before_r2:
                    raise RuntimeError("sentinel round 2 creation failed")
                self.checkpoint["round2_id"] = r2_id
                save_json(CHECKPOINT, self.checkpoint)
            else:
                r2_id = self.checkpoint["round2_id"]
            log("using ProphetSentinel round_id=%s for market_id=%s" % (r2_id, m2_id))

            self.write_to(
                "eco2:bounty",
                PROPHET_SENTINEL_ADDRESS,
                "fund_signal_bounty_payable",
                args=[r2_id, 10 ** 16],
                account=self.main,
                value=2 * 10 ** 16,
            )
            self.write_to(
                "eco2:forecaster",
                PROPHET_SENTINEL_ADDRESS,
                "register_forecaster_signal_payable",
                args=[r2_id, 8000, "https://github.com/ethereum/EIPS/blob/master/EIPS/eip-4844.md"],
                account=alice,
                value=10 ** 16,
            )
            self.record("eco2:ready", {"tx_hash": None, "market_id": m2_id, "round_id": r2_id, "recorded_at": now_iso()})

        rnd2 = self.read_json(PROPHET_SENTINEL_ADDRESS, "get_round", [r2_id])
        if rnd2["status"] == "OPEN":
            self.wait_until(int(rnd2["forecast_lock_epoch"]), "ProphetSentinel Round #2 forecast lock")
            self.write_to("eco2:audit", PROPHET_SENTINEL_ADDRESS, "audit_forecaster_swarm", args=[r2_id], account=self.main, attempts=3)

        # Open Epoch 2 bound to Market #21 + Sentinel Round #5
        if "epoch2:route" not in self.checkpoint["steps"]:
            self.write("epoch2:propose", "propose_routing_epoch_payable", [DEEP_REFERENCE, m2_id], account=self.main, value=BOND)
            grid2_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
            self.write("epoch2:sub_senior", "subscribe_senior_tranche_payable", [], account=alice, value=15 * 10 ** 17)
            self.write("epoch2:sub_junior", "subscribe_junior_tranche_payable", [], account=bob, value=10 * 10 ** 17)
            self.write("epoch2:sentinel", "sync_sentinel_signal", ["2", r2_id], account=self.main)

            ep2 = self.epoch_state(2)
            expected2 = int(ep2["senior_commit_wei"]) + int(ep2["junior_commit_wei"])
            self.wait_until(int(ep2["subscription_close_epoch"]), "Epoch 2 subscription close")
            self.wait_grid_balance(self.address, grid2_before + expected2, "Epoch 2 Grid PGT backing")

            self.write("epoch2:route", "execute_epoch_routing", ["2"], account=self.main, attempts=3)
            ep2 = self.epoch_state(2)
            log("Epoch 2 routed: mode=%s side=%s alloc_bps=%s deployed=%s" % (ep2["routing_mode"], ep2["routed_side"], ep2["allocation_bps"], ep2["derived_active_deployment_amount"]))

            deadline = time.time() + 300
            while time.time() < deadline:
                pv2 = self.read_json(PROPHET_GRID_ADDRESS, "preview_payout", [m2_id, self.address])
                if int(pv2.get("yes_shares", 0)) > 0:
                    break
                time.sleep(8)

        mkt = self.read_json(PROPHET_GRID_ADDRESS, "get_market", [m2_id])
        if mkt["status"] == "OPEN":
            self.wait_until(int(mkt["close_epoch"]), "ProphetGrid Market #2 close")
            self.write_to("grid2:resolve", PROPHET_GRID_ADDRESS, "resolve_market_via_consensus", [m2_id, "https://github.com/ethereum/EIPS/blob/master/EIPS/eip-4844.md"], account=self.main, attempts=3)
            mkt = self.read_json(PROPHET_GRID_ADDRESS, "get_market", [m2_id])
        if mkt["status"] == "PROVISIONAL":
            self.wait_until(int(mkt["challenge_deadline_epoch"]), "ProphetGrid Market #2 challenge deadline")
            self.write_to("grid2:finalize", PROPHET_GRID_ADDRESS, "finalize_market_settlement", [m2_id], account=self.main)

        if "epoch2:reconcile" not in self.checkpoint["steps"]:
            grid_pre_claim = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
            self.write("epoch2:initiate_claim", "initiate_grid_claim", ["2"], account=self.main)
            deadline = time.time() + 300
            while time.time() < deadline:
                cur_g = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [self.address]))
                pv = self.read_json(PROPHET_GRID_ADDRESS, "preview_payout", [m2_id, self.address])
                if cur_g > grid_pre_claim and int(pv.get("yes_shares", 0)) == 0:
                    break
                time.sleep(8)
            self.write("epoch2:reconcile", "reconcile_grid_settlement", ["2"], account=self.main)

        # Test holder-bound protection: unauthorized carol rejected by simulation!
        unauth_blocked = False
        try:
            self.client.estimate_transaction_fees_for_write(
                address=self.address, function_name="withdraw_entitled_pgt", account=carol, args=[10 ** 15], value=0
            )
        except Exception as exc:  # noqa: BLE001
            unauth_blocked = True
            self.checkpoint["unauthorized_caller_proof"] = {"caller": carol.address, "rejected": True, "error": str(exc)[:180]}
            save_json(CHECKPOINT, self.checkpoint)
        if not unauth_blocked:
            raise RuntimeError("unauthorized caller fee simulation unexpectedly succeeded")

        if "epoch2:pgt_bob" not in self.checkpoint["steps"]:
            # Claim Epoch 2 entitlements and withdraw PGT to Alice & Bob!
            self.write("epoch2:claim_alice", "claim_epoch_entitlement", ["2"], account=alice)
            self.write("epoch2:claim_bob", "claim_epoch_entitlement", ["2"], account=bob)
            a_ent = int(self.syn_holder(alice.address)["entitled_pgt_balance"])
            b_ent = int(self.syn_holder(bob.address)["entitled_pgt_balance"])
            a_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [alice.address]))
            b_before = int(self.read(PROPHET_GRID_ADDRESS, "token_balance_of", [bob.address]))
            self.write("epoch2:pgt_alice_part1", "withdraw_entitled_pgt", [a_ent // 2], account=alice)
            self.write("epoch2:pgt_alice_part2", "withdraw_entitled_pgt", [a_ent - (a_ent // 2)], account=alice)
            self.write("epoch2:pgt_bob", "withdraw_entitled_pgt", [b_ent], account=bob)
            self.wait_grid_balance(alice.address, a_before + a_ent, "Alice Epoch 2 Grid PGT payout")
            self.wait_grid_balance(bob.address, b_before + b_ent, "Bob Epoch 2 Grid PGT payout")

        # Sweep native fees & routing bond so 0 wei native residue remains!
        self.write("sweep:main", "claim_refundable_balance", [], account=self.main)
        self.write("sweep:alice", "claim_refundable_balance", [], account=alice)
        self.write("sweep:bob", "claim_refundable_balance", [], account=bob)

        self.build_evidence()

    def build_evidence(self) -> None:
        log("building on-chain evidence")
        s = self.syn_summary()
        raw = normalize_lf(CONTRACT.read_bytes())
        local_sha = sha256_hex(raw)
        git_sha = None
        try:
            blob = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", "HEAD:contracts/prophet_syndicate.py"], capture_output=True, check=True).stdout
            git_sha = sha256_hex(normalize_lf(blob))
        except Exception:
            pass
        remote_sha = None
        try:
            r = requests.get(RAW_CONTRACT_URL, timeout=30)
            if r.status_code == 200:
                remote_sha = sha256_hex(normalize_lf(r.content))
        except Exception:
            pass
        chain_bytes = chain_sha = None
        try:
            res = with_retries(lambda: self.client.provider.make_request("gen_getContractCode", [self.address]), "gen_getContractCode")
            chain_bytes, chain_sha = decode_code((res or {}).get("result"))
        except Exception:
            pass

        vault_bal = int(self.w3.eth.get_balance(self.address))
        evidence = {
            "project": "ProphetSyndicate",
            "milestone": "milestone-v2",
            "network": "studionet",
            "chain_id": CHAIN_ID,
            "rpc_url": RPC_URL,
            "contract_address": self.address,
            "deployer": self.main.address,
            "deployed_at": self.checkpoint["steps"].get("deploy", {}).get("recorded_at"),
            "generated_at": now_iso(),
            "runner_pin": RUNNER_PIN,
            "prophet_grid_address": PROPHET_GRID_ADDRESS,
            "prophet_sentinel_address": PROPHET_SENTINEL_ADDRESS,
            "market_id": self.checkpoint.get("market2_id") or self.checkpoint.get("market_id"),
            "sentinel_round_id": self.checkpoint.get("round2_id") or self.checkpoint.get("round_id"),
            "epoch1_timeout_recovery": {"market_id": self.checkpoint.get("market_id"), "round_id": self.checkpoint.get("round_id")},
            "feeds": {"macro_volatility": MACRO_FEED_URL, "prophet_grid_depth": MARKET_DEPTH_URL},
            "windows": {"subscription_seconds": SUBSCRIPTION_WINDOW, "challenge_seconds": CHALLENGE_WINDOW, "audit_timeout_seconds": AUDIT_TIMEOUT},
            "signers": {"deployer": self.main.address, **{k: v.address for k, v in self.burners.items()}},
            "constructor_args": [PROPHET_GRID_ADDRESS, MACRO_FEED_URL, MARKET_DEPTH_URL, str(TRANCHE_CAP), str(BOND), SUBSCRIPTION_WINDOW, CHALLENGE_WINDOW, AUDIT_TIMEOUT, PROPHET_SENTINEL_ADDRESS],
            "transactions": [t for t in self.checkpoint["transactions"] if t.get("tx_hash")],
            "partial_principal_proof": self.checkpoint.get("partial_principal_proof", {}),
            "refund_proof": self.checkpoint.get("refund_proof", {}),
            "unauthorized_caller_proof": self.checkpoint.get("unauthorized_caller_proof", {}),
            "onchain_state": s,
            "native_balance_of_vault_wei": str(vault_bal),
            "native_balance_matches_ledger": vault_bal == int(s["native_custody_balance"]),
            "sha256_identity": {
                "local_lf_sha256": local_sha, "local_lf_bytes": len(raw),
                "git_blob_sha256": git_sha, "github_raw_sha256": remote_sha,
                "onchain_sha256": chain_sha, "onchain_bytes": chain_bytes,
                "match_local_onchain": local_sha == chain_sha,
                "match_all_four": bool(remote_sha) and local_sha == git_sha == chain_sha == remote_sha,
            },
            "explorer": "%s/address/%s" % (EXPLORER, self.address),
        }
        save_json(EVIDENCE_FILE, evidence)
        log("invariants ok=%s, txs=%d, native_custody=%s" % (s["ok"], len(evidence["transactions"]), s["native_custody_balance"]))


def main() -> int:
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--status", action="store_true")
    p.add_argument("--evidence-only", action="store_true")
    args = p.parse_args()
    if args.status:
        cp = load_json(CHECKPOINT, {})
        print(json.dumps({"contract_address": cp.get("contract_address"), "steps": sorted(cp.get("steps", {}).keys())}, indent=2))
        return 0
    pk = os.environ.get("GENLAYER_PRIVATE_KEY", "")
    if not pk:
        raise SystemExit("GENLAYER_PRIVATE_KEY missing in .env")
    r = Runner(pk)
    if args.evidence_only:
        r.build_evidence()
        return 0
    r.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
