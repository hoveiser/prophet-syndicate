import { useState } from "react";
import { GEN } from "../config";
import { formatGen, wei } from "../lib/model";
import type { EpochState, HolderAccounting, Summary } from "../types";

type Act = (label: string, functionName: string, args?: unknown[], valueWei?: bigint) => Promise<void>;

interface Props {
  summary: Summary | null;
  holder: HolderAccounting | null;
  activeEpoch: EpochState | null;
  chainVaultWei: bigint | null;
  busy: string;
  onAct: Act;
}

export function CustodyLedgerPanel({ summary, holder, activeEpoch, chainVaultWei, busy, onAct }: Props) {
  const [pgtAmountGen, setPgtAmountGen] = useState("0.1");
  const [trancheSelect, setTrancheSelect] = useState<"SENIOR" | "JUNIOR">("SENIOR");

  const partition = summary?.partition ?? {};
  const claimable = wei(partition.claimable_wei);
  const bonds = wei(partition.locked_bond_wei);
  const pool = wei(partition.yield_pool_wei);
  const ledgerCustody = wei(summary?.native_custody_balance);
  const bucketed = claimable + bonds + pool;
  const isExact = bucketed === ledgerCustody;

  const pgt = summary?.pgt_accounting;
  const cumReconciled = wei(pgt?.cumulative_pgt_reconciled);
  const cumWithdrawn = wei(pgt?.cumulative_pgt_withdrawn);

  const idleSenior = wei(holder?.idle_senior_principal_pgt);
  const idleJunior = wei(holder?.idle_junior_principal_pgt);
  const entitledPgt = wei(holder?.entitled_pgt_balance);
  const myClaimable = wei(holder?.claimable_wei);
  const lastRejection = holder?.last_rejection || "";

  const parsedWei = (() => {
    const n = Number(pgtAmountGen);
    if (!Number.isFinite(n) || n <= 0) return 0n;
    return BigInt(Math.round(n * 1_000_000)) * (GEN / 1_000_000n);
  })();

  const canClaimEpoch = Boolean(
    activeEpoch &&
      (activeEpoch.status === "SETTLED" || activeEpoch.status === "REFUNDABLE_ZERO_UTILIZATION") &&
      (wei(holder?.active_epoch_senior_pgt) + wei(holder?.active_epoch_junior_pgt) > 0n) &&
      !holder?.active_epoch_settled,
  );

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Holder-Bound PGT & Zero-Residue Custody Desk</div>
          <div className="mono text-[11px] text-mute">
            domain-isolated PGT entitlements, partial principal preservation & EOA native payouts
          </div>
        </div>
        <span className={`tag ${isExact ? "text-senior border-senior/40" : "text-rose border-rose/40"}`}>
          {isExact ? "0 WEI RESIDUE INVARIANT HELD" : "CONSERVATION RECHECK"}
        </span>
      </div>

      <div className="space-y-4 px-4 py-3">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded border border-ridge bg-obsidian p-3 space-y-2.5">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-xs uppercase tracking-wider text-junior font-semibold">Domain A: Per-Holder PGT</span>
              <span className="mono text-xs text-white font-bold">{formatGen(wei(pgt?.entitled_pgt_total))} Entitled</span>
            </div>
            <div className="space-y-1 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Idle Senior / Junior:</span>
                <span className="mono text-white">
                  {formatGen(wei(pgt?.idle_senior_pgt))} / {formatGen(wei(pgt?.idle_junior_pgt))} PGT
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Epoch Locked PGT:</span>
                <span className="mono text-junior">{formatGen(wei(pgt?.epoch_locked_pgt))} PGT</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Unclaimed Settled PGT:</span>
                <span className="mono text-white">{formatGen(wei(pgt?.epoch_unclaimed_settled_pgt))} PGT</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Cumulative Reconciled:</span>
                <span className="mono text-senior">{formatGen(cumReconciled)} PGT</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Cumulative Withdrawn:</span>
                <span className="mono text-white">{formatGen(cumWithdrawn)} PGT</span>
              </div>
            </div>
          </div>

          <div className="rounded border border-ridge bg-obsidian p-3 space-y-2.5">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-xs uppercase tracking-wider text-senior font-semibold">Domain B: Native GEN Custody</span>
              <span className="mono text-xs text-white font-bold">{formatGen(ledgerCustody)} GEN</span>
            </div>
            <div className="space-y-1 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Active Routing Bonds:</span>
                <span className="mono text-white">{formatGen(bonds)} GEN</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Refundable Credits:</span>
                <span className="mono text-white">{formatGen(claimable)} GEN</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Yield & Fee Pool:</span>
                <span className="mono text-rebalance">{formatGen(pool)} GEN</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Stranded Residue:</span>
                <span className="mono text-senior font-bold">{isExact ? "0 wei" : "Check"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Node eth_getBalance:</span>
                <span className="mono text-white">{chainVaultWei !== null ? formatGen(chainVaultWei) : "Syncing..."} GEN</span>
              </div>
            </div>
          </div>
        </div>

        <div className="rounded border border-ridge bg-surface/30 p-3 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-white">Connected Holder Entitlements & Partial Withdrawal</span>
            {lastRejection && (
              <span className="text-[11px] text-rose mono bg-rose/10 px-2 py-0.5 rounded border border-rose/30">
                {lastRejection}
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">Idle Senior PGT:</div>
              <div className="mono text-senior font-bold mt-1">{formatGen(idleSenior)}</div>
            </div>
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">Idle Junior PGT:</div>
              <div className="mono text-junior font-bold mt-1">{formatGen(idleJunior)}</div>
            </div>
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">Entitled PGT Balance:</div>
              <div className="mono text-white font-bold mt-1">{formatGen(entitledPgt)}</div>
            </div>
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">Claimable Native GEN:</div>
              <div className="mono text-senior font-bold mt-1">{formatGen(myClaimable)}</div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
            <select
              className="field py-1 text-xs"
              value={trancheSelect}
              onChange={(e) => setTrancheSelect(e.target.value as "SENIOR" | "JUNIOR")}
            >
              <option value="SENIOR">SENIOR</option>
              <option value="JUNIOR">JUNIOR</option>
            </select>
            <input
              className="field w-28 py-1 text-xs"
              value={pgtAmountGen}
              onChange={(e) => setPgtAmountGen(e.target.value)}
              placeholder="Amount GEN/PGT"
            />
            <button
              className="action-ghost text-xs"
              disabled={Boolean(busy) || parsedWei <= 0n}
              onClick={() => void onAct("Deposit Idle Principal", "deposit_principal_payable", [trancheSelect], parsedWei)}
            >
              Deposit Idle Principal
            </button>
            <button
              className="action-ghost text-xs"
              disabled={Boolean(busy) || parsedWei <= 0n}
              onClick={() => void onAct("Withdraw Partial Principal PGT", "withdraw_principal_pgt", [trancheSelect, parsedWei])}
            >
              Withdraw Idle Principal PGT
            </button>
            <button
              className="action-primary text-xs"
              disabled={Boolean(busy) || parsedWei <= 0n || parsedWei > entitledPgt}
              onClick={() => void onAct("Withdraw Entitled PGT", "withdraw_entitled_pgt", [parsedWei])}
            >
              Withdraw Entitled PGT
            </button>
            {canClaimEpoch && activeEpoch && (
              <button
                className="action text-xs"
                disabled={Boolean(busy)}
                onClick={() => void onAct("Claim Epoch Entitlement", "claim_epoch_entitlement", [activeEpoch.epoch_id])}
              >
                Claim Epoch #{activeEpoch.epoch_id} Entitlement
              </button>
            )}
            {myClaimable > 0n && (
              <button
                className="action-primary text-xs"
                disabled={Boolean(busy)}
                onClick={() => void onAct("Withdraw Native GEN Refund", "claim_refundable_balance", [])}
              >
                Withdraw {formatGen(myClaimable)} GEN
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
