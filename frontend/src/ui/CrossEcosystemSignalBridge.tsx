import { useState } from "react";
import { CONTRACT_ADDRESS, PROPHET_GRID_ADDRESS, PROPHET_SENTINEL_ADDRESS } from "../config";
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
  const [roundInput, setRoundInput] = useState(activeEpoch?.sentinel_round_id || "1");
  const sentinelAddress = summary?.prophet_sentinel_address || PROPHET_SENTINEL_ADDRESS;
  const gridAddress = summary?.prophet_grid_address || PROPHET_GRID_ADDRESS;

  const sentinelStatus = summary?.sentinel_probe_status || "NOT_PROBED";
  const gridStatus = summary?.linked_probe_status || "NOT_PROBED";

  const authBps = Number(activeEpoch?.sentinel_authenticity_bps || "0");
  const probBps = Number(activeEpoch?.sentinel_calibrated_prob_bps || "0");
  const verifiedCount = activeEpoch?.sentinel_verified_count || "0";
  const synced = Boolean(activeEpoch?.sentinel_synced);

  const pos = activeEpoch?.grid_position;
  const gridMarketId = pos?.market_id || activeEpoch?.market_id || "17";
  const routedSide = activeEpoch?.routed_side || pos?.routed_side || "NONE";
  const deployedAmt = wei(pos?.pgt_deployed ?? activeEpoch?.derived_active_deployment_amount);
  const unroutedAmt = wei(activeEpoch?.unrouted_senior_pgt) + wei(activeEpoch?.unrouted_junior_pgt);
  const claimInitiated = Boolean(pos?.claim_initiated);
  const reconciled = Boolean(pos?.reconciled ?? activeEpoch?.grid_position_reconciled);
  const verifiedReturn = wei(pos?.verified_grid_return_pgt ?? activeEpoch?.grid_reconciled_pgt);

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Sentinel-Driven Signal Bridge & Verified Grid Reconciliation</div>
          <div className="mono text-[11px] text-mute">
            ProphetSentinel v2 ({shortAddress(sentinelAddress)}) -&gt; ProphetSyndicate v2 -&gt; ProphetGrid ({shortAddress(gridAddress)})
          </div>
        </div>
        <div className="flex gap-2">
          <span className={`tag ${synced ? "text-senior border-senior/40" : "text-mute"}`}>
            Sentinel: {sentinelStatus.replace(/_/g, " ")}
          </span>
          <span className={`tag ${gridStatus.startsWith("ACTIVE") ? "text-senior border-senior/40" : "text-mute"}`}>
            Grid: {gridStatus.replace(/_/g, " ")}
          </span>
        </div>
      </div>

      <div className="space-y-4 px-4 py-3">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="rounded border border-ridge bg-obsidian/70 p-3 flex flex-col justify-between">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-mute">1. Oracle Signal Origin</div>
              <div className="font-bold text-sm text-senior mt-1">ProphetSentinel v2</div>
              <div className="mono text-[11px] text-mute truncate mt-1">{shortAddress(sentinelAddress)}</div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Round / Verified Agents:</span>
                <span className="mono text-white">#{activeEpoch?.sentinel_round_id || "-"} / {verifiedCount} verified</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Source Authenticity:</span>
                <span className="mono text-senior">{(authBps / 100).toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Ensemble Probability:</span>
                <span className="mono text-junior">{(probBps / 100).toFixed(2)}%</span>
              </div>
            </div>
          </div>

          <div className="rounded border border-senior/40 bg-obsidian p-3 flex flex-col justify-between">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-senior">2. Deterministic Router</div>
              <div className="font-bold text-sm text-white mt-1">ProphetSyndicate Milestone v2</div>
              <div className="mono text-[11px] text-senior truncate mt-1">{shortAddress(CONTRACT_ADDRESS)}</div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Routing Mode:</span>
                <span className="mono text-white">{activeEpoch?.routing_mode || "AWAITING SYNC"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Direction / Split (Sr/Jr):</span>
                <span className="mono text-senior">
                  {routedSide} / {Number(activeEpoch?.senior_allocation_bps || "0") / 100}% Sr · {Number(activeEpoch?.junior_allocation_bps || "0") / 100}% Jr
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Unrouted Reserve:</span>
                <span className="mono text-white">{formatGen(unroutedAmt)} PGT</span>
              </div>
            </div>
          </div>

          <div className="rounded border border-ridge bg-obsidian/70 p-3 flex flex-col justify-between">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-mute">3. Verified Grid Settlement</div>
              <div className="font-bold text-sm text-junior mt-1">ProphetGrid Market #{gridMarketId}</div>
              <div className="mono text-[11px] text-mute truncate mt-1">{shortAddress(gridAddress)}</div>
            </div>
            <div className="mt-3 pt-2 border-t border-ridge/60 space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-mute">Deployed PGT:</span>
                <span className="mono text-junior">{formatGen(deployedAmt)} PGT ({routedSide})</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Claim Status:</span>
                <span className="mono text-white">{reconciled ? "RECONCILED" : claimInitiated ? "CLAIM_INITIATED" : "OPEN"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Verified Return Delta:</span>
                <span className="mono text-senior">{reconciled ? `${formatGen(verifiedReturn)} PGT` : "Pending"}</span>
              </div>
            </div>
          </div>
        </div>

        {activeEpoch && (
          <div className="rounded border border-ridge bg-surface/50 p-3 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs">
              <span className="text-mute">Epoch #{activeEpoch.epoch_id} Round:</span>
              <input
                className="field w-16 text-xs py-1"
                value={roundInput}
                onChange={(e) => setRoundInput(e.target.value.replace(/[^0-9]/g, ""))}
              />
              <button
                className="action-ghost text-xs"
                disabled={Boolean(busy) || activeEpoch.grid_position_deployed}
                onClick={() => void onAct("Sync Sentinel Signal", "sync_sentinel_signal", [activeEpoch.epoch_id, roundInput || "1"])}
              >
                Sync Sentinel Signal
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {activeEpoch.phase === "AWAITING_CONSENSUS_AUDIT" && (
                <button
                  className="action-primary text-xs"
                  disabled={Boolean(busy) || !synced}
                  onClick={() => void onAct("Execute Epoch Routing", "execute_epoch_routing", [activeEpoch.epoch_id])}
                >
                  Execute Sentinel-Driven Routing
                </button>
              )}
              {activeEpoch.status === "FINALIZED" && deployedAmt > 0n && !claimInitiated && (
                <button
                  className="action-primary text-xs"
                  disabled={Boolean(busy)}
                  onClick={() => void onAct("Initiate Grid Claim", "initiate_grid_claim", [activeEpoch.epoch_id])}
                >
                  Initiate Grid Claim
                </button>
              )}
              {activeEpoch.status === "FINALIZED" && claimInitiated && !reconciled && (
                <button
                  className="action-primary text-xs"
                  disabled={Boolean(busy)}
                  onClick={() => void onAct("Reconcile Grid Settlement", "reconcile_grid_settlement", [activeEpoch.epoch_id])}
                >
                  Reconcile Verified Grid Return
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
