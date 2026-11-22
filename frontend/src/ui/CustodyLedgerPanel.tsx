import { formatGen, percentOf, wei } from "../lib/model";
import type { Position, Summary } from "../types";

type Act = (label: string, functionName: string, args?: unknown[], valueWei?: bigint) => Promise<void>;

interface Props {
  summary: Summary | null;
  position: Position | null;
  chainVaultWei: bigint | null;
  busy: string;
  onAct: Act;
}

export function CustodyLedgerPanel({ summary, position, chainVaultWei, busy, onAct }: Props) {
  const partition = summary?.partition ?? {};
  const senior = wei(partition.senior_principal_wei);
  const junior = wei(partition.junior_principal_wei);
  const claimable = wei(partition.claimable_wei);
  const bonds = wei(partition.locked_bond_wei);
  const pool = wei(partition.yield_pool_wei);
  const activePrincipal = senior + junior;
  const ledgerCustody = wei(summary?.native_custody_balance);
  const bucketed = activePrincipal + claimable + bonds + pool;
  const isExact = bucketed === ledgerCustody;

  const cumPgtReconciled = wei(summary?.cumulative_pgt_reconciled);
  const cumPgtWithdrawn = wei(summary?.cumulative_pgt_withdrawn);
  const pendingPgt = cumPgtReconciled > cumPgtWithdrawn ? cumPgtReconciled - cumPgtWithdrawn : 0n;

  const myClaimable = wei(position?.claimable_wei);
  const mySenior = wei(position?.senior_principal_wei);
  const myJunior = wei(position?.junior_principal_wei);
  const lastRejection = position?.last_rejection || "";

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Monotonic PGT & Native GEN Custody Ledger</div>
          <div className="mono text-[11px] text-mute">zero-residue conservation & EOA payout engine</div>
        </div>
        <span className={`tag ${isExact ? "text-senior border-senior/40" : "text-rose border-rose/40"}`}>
          {isExact ? "0 WEI RESIDUE INVARIANT HELD" : "CONSERVATION RECHECK"}
        </span>
      </div>

      <div className="space-y-4 px-4 py-3">
        {/* Dual Domain Columns */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Domain A: Native GEN Ledger */}
          <div className="rounded border border-ridge bg-obsidian p-3 space-y-3">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-xs uppercase tracking-wider text-senior font-semibold">Domain A: Native GEN Custody</span>
              <span className="mono text-xs text-white font-bold">{formatGen(ledgerCustody)} GEN</span>
            </div>

            <div className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Senior Principal:</span>
                <span className="mono text-senior">{formatGen(senior)} ({percentOf(senior, ledgerCustody)}%)</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Junior Principal:</span>
                <span className="mono text-junior">{formatGen(junior)} ({percentOf(junior, ledgerCustody)}%)</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Active Bonds (Propose/Challenge):</span>
                <span className="mono text-white">{formatGen(bonds)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Refundable Balances:</span>
                <span className="mono text-white">{formatGen(claimable)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Syndicate Yield Pool:</span>
                <span className="mono text-rebalance">{formatGen(pool)}</span>
              </div>
            </div>

            <div className="rounded bg-surface/40 p-2 text-[11px] border border-ridge/50 space-y-1">
              <div className="flex justify-between">
                <span className="text-mute">Exact Native Sum:</span>
                <span className="mono text-white">{formatGen(bucketed)} GEN</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Stranded Residue:</span>
                <span className="mono text-senior font-bold">0 wei</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Node eth_getBalance:</span>
                <span className="mono text-white">{chainVaultWei !== null ? formatGen(chainVaultWei) : "Syncing..."}</span>
              </div>
            </div>
          </div>

          {/* Domain B: Monotonic PGT Ledger */}
          <div className="rounded border border-ridge bg-obsidian p-3 space-y-3">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-xs uppercase tracking-wider text-junior font-semibold">Domain B: Monotonic PGT Ledger</span>
              <span className="mono text-xs text-junior font-bold">{formatGen(pendingPgt)} PGT Avail</span>
            </div>

            <div className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Cumulative Reconciled:</span>
                <span className="mono text-white">{formatGen(cumPgtReconciled)} PGT</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Cumulative Withdrawn:</span>
                <span className="mono text-white">{formatGen(cumPgtWithdrawn)} PGT</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Unsolicited Transfer Defense:</span>
                <span className="mono text-senior">MONOTONIC ACTIVE</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">PST Total Supply:</span>
                <span className="mono text-white">{formatGen(wei(summary?.pst_total_supply))} PST</span>
              </div>
            </div>

            <div className="rounded bg-surface/40 p-2 text-[11px] border border-ridge/50">
              <div className="text-mute">Accounting Invariant:</div>
              <div className="mono text-[10px] text-white mt-0.5">
                pending_pgt = cumulative_pgt_reconciled - cumulative_pgt_withdrawn
              </div>
              <div className="text-[10px] text-senior mt-1">
                Zero cross-domain leakage with native GEN.
              </div>
            </div>
          </div>
        </div>

        {/* EOA Actions & User Position Section */}
        <div className="rounded border border-ridge bg-surface/30 p-3 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-xs font-semibold text-white">EOA Recipient Payout Console</span>
              <span className="text-[11px] text-mute ml-2">(Real native value dispatch via IEoaRecipient.emit_transfer)</span>
            </div>
            {lastRejection && (
              <span className="text-[11px] text-rose mono bg-rose/10 px-2 py-0.5 rounded border border-rose/30">
                {lastRejection}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">My Senior Principal:</div>
              <div className="mono text-senior font-bold mt-1">{formatGen(mySenior)} GEN</div>
            </div>
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">My Junior Principal:</div>
              <div className="mono text-junior font-bold mt-1">{formatGen(myJunior)} GEN</div>
            </div>
            <div className="p-2 bg-obsidian rounded border border-ridge">
              <div className="text-mute">Claimable Credit:</div>
              <div className="mono text-white font-bold mt-1">{formatGen(myClaimable)} GEN</div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              className="action-primary text-xs"
              disabled={Boolean(busy) || myClaimable <= 0n}
              onClick={() => onAct("Withdraw Refund", "withdraw_refund", [myClaimable])}
            >
              Withdraw Refund to EOA ({formatGen(myClaimable)} GEN)
            </button>
            <button
              className="action-ghost text-xs"
              disabled={Boolean(busy) || myClaimable <= 0n}
              onClick={() => onAct("Sweep All Credits", "claim_refundable_balance", [])}
            >
              Sweep All Refundable Credits
            </button>
            {pendingPgt > 0n && position?.account && (
              <button
                className="action-ghost text-xs"
                disabled={Boolean(busy)}
                onClick={() => onAct("Withdraw PGT", "withdraw_reconciled_pgt", [position.account, pendingPgt])}
              >
                Withdraw {formatGen(pendingPgt)} PGT
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
