import { PROPHET_GRID_ADDRESS, PROPHET_SENTINEL_ADDRESS, CONTRACT_ADDRESS } from "../config";
import { formatGen, shortAddress, wei } from "../lib/model";
import type { EpochState, Summary } from "../types";

type Act = (label: string, functionName: string, args?: unknown[], valueWei?: bigint) => Promise<void>;

interface Props {
  summary: Summary | null;
  activeEpoch: EpochState | null;
  busy: string;
  onAct: Act;
}

export function CrossEcosystemSignalBridge({ summary, activeEpoch, busy, onAct }: Props) {
  const sentinelAddress = summary?.prophet_sentinel_address || PROPHET_SENTINEL_ADDRESS;
  const gridAddress = summary?.linked_prophet_grid_address || PROPHET_GRID_ADDRESS;
  const syndicateAddress = CONTRACT_ADDRESS;

  const sentinelStatus = summary?.sentinel_probe_status || "NOT_PROBED";
  const gridStatus = summary?.linked_probe_status || "NOT_PROBED";

  const roundId = activeEpoch?.sentinel_round_id || "1";
  const authBps = Number(activeEpoch?.sentinel_authenticity_bps || "9000");
  const probBps = Number(activeEpoch?.sentinel_calibrated_prob_bps || "5000");

  const gridDeployed = activeEpoch?.grid_position_deployed === true || activeEpoch?.grid_position_deployed === "true";
  const gridReconciled = activeEpoch?.grid_position_reconciled === true || activeEpoch?.grid_position_reconciled === "true";
  const gridMarketId = activeEpoch?.grid_market_id || "10";
  const gridSide = activeEpoch?.grid_side || "YES";
  const deployedAmt = wei(activeEpoch?.grid_deployed_amount);
  const reconciledPgt = wei(activeEpoch?.grid_reconciled_pgt);

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Cross-Ecosystem Signal Bridge</div>
          <div className="mono text-[11px] text-mute">ProphetSentinel → ProphetSyndicate → ProphetGrid</div>
        </div>
        <div className="flex gap-2">
          <span className={`tag ${sentinelStatus.includes("SYNCED") ? "text-senior border-senior/40" : "text-mute"}`}>
            Sentinel: {sentinelStatus.replace("_", " ")}
          </span>
          <span className={`tag ${gridStatus.startsWith("VERIFIED") ? "text-senior border-senior/40" : "text-mute"}`}>
            Grid: {gridStatus.replace("_", " ")}
          </span>
        </div>
      </div>

      <div className="space-y-4 px-4 py-3">
        {/* Topology Node Map */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* Node 1: Sentinel */}
          <div className="rounded border border-ridge bg-obsidian/70 p-3 flex flex-col justify-between">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-mute">Source (Signal Validator)</div>
              <div className="font-bold text-sm text-senior mt-1">ProphetSentinel</div>
              <div className="mono text-[11px] text-mute truncate mt-1" title={sentinelAddress}>
                {shortAddress(sentinelAddress)}
              </div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Round ID:</span>
                <span className="mono text-white">#{roundId}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Authenticity:</span>
                <span className="mono text-senior">{(authBps / 100).toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Probability:</span>
                <span className="mono text-junior">{(probBps / 100).toFixed(2)}%</span>
              </div>
            </div>
          </div>

          {/* Node 2: Syndicate (Router) */}
          <div className="rounded border border-senior/40 bg-obsidian p-3 flex flex-col justify-between shadow-sm">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-senior">Router (Capital Desk)</div>
              <div className="font-bold text-sm text-white mt-1">ProphetSyndicate v1</div>
              <div className="mono text-[11px] text-senior truncate mt-1" title={syndicateAddress}>
                {shortAddress(syndicateAddress)}
              </div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Active Epoch:</span>
                <span className="mono text-white">{activeEpoch ? `#${activeEpoch.epoch_id}` : "Idle"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Phase:</span>
                <span className="mono text-senior">{activeEpoch?.phase || "READY"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Routing Band:</span>
                <span className="mono text-junior truncate max-w-[8rem]">{activeEpoch?.routing_band || "Awaiting"}</span>
              </div>
            </div>
          </div>

          {/* Node 3: Grid */}
          <div className="rounded border border-ridge bg-obsidian/70 p-3 flex flex-col justify-between">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-mute">Target (Execution Venue)</div>
              <div className="font-bold text-sm text-junior mt-1">ProphetGrid Core</div>
              <div className="mono text-[11px] text-mute truncate mt-1" title={gridAddress}>
                {shortAddress(gridAddress)}
              </div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Market / Side:</span>
                <span className="mono text-white">M#{gridMarketId} ({gridSide})</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Capital Deployed:</span>
                <span className="mono text-junior">{formatGen(deployedAmt)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">PGT Reconciled:</span>
                <span className="mono text-senior">{reconciledPgt > 0n ? `${formatGen(reconciledPgt)} PGT` : (gridReconciled ? "0 PGT" : "Pending")}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Live Bridge Routing Actions */}
        {activeEpoch && (
          <div className="rounded border border-ridge bg-surface/50 p-3 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-mute">
              Epoch <span className="mono text-white">#{activeEpoch.epoch_id}</span> Cross-Contract State:
              {gridDeployed ? (
                <span className="ml-2 text-senior font-medium">Position Deployed to Market {gridMarketId}</span>
              ) : (
                <span className="ml-2 text-mute">Signal linked, awaiting consensus routing</span>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                className="action-ghost text-xs"
                disabled={Boolean(busy)}
                onClick={() => onAct("Sync Sentinel Signal", "sync_sentinel_signal_for_tranche", [BigInt(activeEpoch.epoch_id), "1"])}
              >
                Sync Sentinel Signal
              </button>
              {activeEpoch.phase === "READY_TO_SETTLE" && !gridDeployed && deployedAmt > 0n && (
                <button
                  className="action-primary text-xs"
                  disabled={Boolean(busy)}
                  onClick={() => onAct("Deploy to ProphetGrid", "deploy_routed_capital_to_prophet_grid", [BigInt(activeEpoch.epoch_id), "10", "YES"])}
                >
                  Deploy Capital to Grid
                </button>
              )}
              {gridDeployed && !gridReconciled && (
                <button
                  className="action-primary text-xs"
                  disabled={Boolean(busy)}
                  onClick={() => onAct("Reconcile Grid Position", "reconcile_prophet_grid_position", [BigInt(activeEpoch.epoch_id)])}
                >
                  Reconcile PGT Ledger
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
