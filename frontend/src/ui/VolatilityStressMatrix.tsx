import { useState } from "react";
import { GEN } from "../config";
import { computeSentinelRoutingPlan, formatGen, snapGrid, wei } from "../lib/model";
import type { EpochState, Summary } from "../types";

interface Props {
  summary: Summary | null;
  activeEpoch: EpochState | null;
}

const GRID = Array.from({ length: 41 }, (_, index) => index * 250);

export function VolatilityStressMatrix({ summary, activeEpoch }: Props) {
  const last = summary?.epochs?.[summary.epochs.length - 1] ?? activeEpoch ?? null;
  const [volRegimeBps, setVolRegimeBps] = useState(
    Number(snapGrid(wei(last?.vol_regime_bps || last?.quantized_volatility_baseline_bps || "1750")) ?? 1750n),
  );
  const [sentinelProbBps, setSentinelProbBps] = useState(Number(last?.sentinel_calibrated_prob_bps || "8000"));
  const [sentinelAuthBps, setSentinelAuthBps] = useState(Number(last?.sentinel_authenticity_bps || "10000"));
  const [seniorGen, setSeniorGen] = useState(6);
  const [juniorGen, setJuniorGen] = useState(3);

  const seniorPool = BigInt(Math.max(0, seniorGen)) * GEN;
  const juniorPool = BigInt(Math.max(0, juniorGen)) * GEN;
  const preview = computeSentinelRoutingPlan(sentinelAuthBps, sentinelProbBps, volRegimeBps, seniorPool, juniorPool);

  const primaryFeed = summary?.macro_feed_url || "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX";
  const secondaryFeed =
    summary?.market_depth_url || "https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json";

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Sentinel-to-Routing Determinism & Volatility Matrix</div>
          <div className="mono text-[11px] text-mute">
            live replay of contract _compute_routing_plan(auth, prob, vol_regime) on 250-bps grid
          </div>
        </div>
        <div className="flex gap-2">
          <span className="tag text-senior border-senior/40">FAIL-CLOSED ACTIVE</span>
          <span className="tag text-junior border-junior/40">250-BPS GRID</span>
        </div>
      </div>

      <div className="space-y-4 px-4 py-3">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded border border-ridge bg-obsidian p-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-mute font-medium">Primary Volatility Feed</span>
              <span className="text-senior mono text-[10px]">DUAL-SOURCE GATE</span>
            </div>
            <div className="mono text-[11px] text-white truncate mt-1">{primaryFeed.replace("https://", "")}</div>
          </div>
          <div className="rounded border border-ridge bg-obsidian p-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-mute font-medium">Corroborating Macro Feed</span>
              <span className="text-senior mono text-[10px]">DUAL-SOURCE GATE</span>
            </div>
            <div className="mono text-[11px] text-white truncate mt-1">{secondaryFeed.replace("https://", "")}</div>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-[0.85fr_1.15fr]">
          <div className="space-y-2.5 bg-obsidian/60 p-3 rounded border border-ridge text-xs">
            <div>
              <label className="text-mute block mb-1">Sentinel Probability ({(sentinelProbBps / 100).toFixed(2)}%)</label>
              <input
                type="range"
                min={0}
                max={10000}
                step={250}
                className="w-full"
                value={sentinelProbBps}
                onChange={(e) => setSentinelProbBps(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="text-mute block mb-1">Sentinel Authenticity ({(sentinelAuthBps / 100).toFixed(2)}%)</label>
              <input
                type="range"
                min={0}
                max={10000}
                step={250}
                className="w-full"
                value={sentinelAuthBps}
                onChange={(e) => setSentinelAuthBps(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="text-mute block mb-1">Volatility Regime Cap ({volRegimeBps} bps)</label>
              <select
                className="field w-full text-xs"
                value={volRegimeBps}
                onChange={(e) => setVolRegimeBps(Number(e.target.value))}
              >
                {GRID.map((step) => (
                  <option key={step} value={step}>
                    {step} bps ({(step / 100).toFixed(2)}%)
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-mute block mb-1">Senior PGT</label>
                <input
                  type="number"
                  min={0}
                  className="field w-full text-xs"
                  value={seniorGen}
                  onChange={(e) => setSeniorGen(Math.max(0, Number(e.target.value)))}
                />
              </div>
              <div>
                <label className="text-mute block mb-1">Junior PGT</label>
                <input
                  type="number"
                  min={0}
                  className="field w-full text-xs"
                  value={juniorGen}
                  onChange={(e) => setJuniorGen(Math.max(0, Number(e.target.value)))}
                />
              </div>
            </div>
          </div>

          <div className="rounded border border-ridge bg-obsidian/60 p-3 space-y-2.5 text-xs">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-mute">Derived Mode & Side:</span>
              <span className="mono text-senior font-bold">
                {preview.routingMode} ({preview.allocationBps / 100}%)
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2 rounded bg-surface/40 border border-ridge/40">
                <div className="text-mute">Routed to Grid ({preview.routedSide}):</div>
                <div className="mono text-junior font-bold mt-0.5">{formatGen(preview.totalRoutedPgt)} PGT</div>
                <div className="text-[10px] text-mute">
                  S: {formatGen(preview.seniorRoutedPgt, 2)} / J: {formatGen(preview.juniorRoutedPgt, 2)}
                </div>
              </div>
              <div className="p-2 rounded bg-surface/40 border border-ridge/40">
                <div className="text-mute">Unrouted Safe Reserve:</div>
                <div className="mono text-senior font-bold mt-0.5">
                  {formatGen(preview.unroutedSeniorPgt + preview.unroutedJuniorPgt)} PGT
                </div>
                <div className="text-[10px] text-mute">Preserved against trade loss</div>
              </div>
            </div>
            <div className="space-y-1 pt-1 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Volatility Regime Band:</span>
                <span className="mono text-white">{preview.band}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Senior / Junior Yield Rate:</span>
                <span className="mono text-white">
                  {(Number(preview.seniorYieldBps) / 100).toFixed(2)}% / {(Number(preview.juniorYieldBps) / 100).toFixed(2)}%
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
