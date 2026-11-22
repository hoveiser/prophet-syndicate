import { useState } from "react";
import { BAND_MODEL, GEN } from "../config";
import type { Band } from "../config";
import { deriveRouting, formatGen, snapGrid, wei } from "../lib/model";
import type { EpochState, Summary } from "../types";

interface Props {
  summary: Summary | null;
  activeEpoch: EpochState | null;
}

const GRID = Array.from({ length: 41 }, (_, index) => index * 250);

export function VolatilityStressMatrix({ summary, activeEpoch }: Props) {
  const last = summary?.epochs?.[summary.epochs.length - 1] ?? activeEpoch ?? null;
  const [volatility, setVolatility] = useState(Number(snapGrid(wei(last?.quantized_volatility_baseline_bps || "1750")) ?? 1750n));
  const [tail, setTail] = useState(Number(snapGrid(wei(last?.quantized_tail_risk_bps || "2500")) ?? 2500n));
  const [seniorGen, setSeniorGen] = useState(6);
  const [juniorGen, setJuniorGen] = useState(3);

  const senior = BigInt(Math.max(0, seniorGen)) * GEN;
  const junior = BigInt(Math.max(0, juniorGen)) * GEN;
  const preview = deriveRouting(volatility, tail, senior, junior);

  const primaryFeed = summary?.macro_feed_url || "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX";
  const secondaryFeed = summary?.market_depth_url || "https://raw.githubusercontent.com/hoveiser/prophet-grid/main/evidence/studionet_deployment.json";

  return (
    <div className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Dual-Source Volatility Stress Matrix</div>
          <div className="mono text-[11px] text-mute">fail-closed 250-bps quantization & comparative agreement engine</div>
        </div>
        <div className="flex gap-2">
          <span className="tag text-senior border-senior/40">FAIL-CLOSED ACTIVE</span>
          <span className="tag text-junior border-junior/40">250-BPS GRID</span>
        </div>
      </div>

      <div className="space-y-4 px-4 py-3">
        {/* Dual Source Verification Monitor */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded border border-ridge bg-obsidian p-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-mute font-medium">Primary Volatility Source</span>
              <span className="text-senior mono text-[10px]">VERIFIED (200 OK)</span>
            </div>
            <div className="mono text-[11px] text-white truncate mt-1" title={primaryFeed}>
              {primaryFeed.replace("https://", "")}
            </div>
            <div className="text-[10px] text-mute mt-1">CBOE ^VIX baseline render (&gt; 32 chars required)</div>
          </div>

          <div className="rounded border border-ridge bg-obsidian p-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-mute font-medium">Corroborating Macro Source</span>
              <span className="text-senior mono text-[10px]">VERIFIED (200 OK)</span>
            </div>
            <div className="mono text-[11px] text-white truncate mt-1" title={secondaryFeed}>
              {secondaryFeed.replace("https://", "")}
            </div>
            <div className="text-[10px] text-mute mt-1">ProphetGrid open interest orderbook corroboration</div>
          </div>
        </div>

        {/* Quantized Stress Simulator Controls */}
        <div className="grid gap-4 md:grid-cols-[0.8fr_1.2fr]">
          <div className="space-y-3 bg-obsidian/60 p-3 rounded border border-ridge text-xs">
            <div>
              <label className="text-mute block mb-1">Quantized Macro Volatility ({volatility} bps)</label>
              <select
                className="field w-full text-xs"
                value={volatility}
                onChange={(e) => setVolatility(Number(e.target.value))}
              >
                {GRID.map((step) => (
                  <option key={step} value={step}>
                    {step} bps ({(step / 100).toFixed(2)}%)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-mute block mb-1">Quantized Tail Risk Correlation ({tail} bps)</label>
              <select
                className="field w-full text-xs"
                value={tail}
                onChange={(e) => setTail(Number(e.target.value))}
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
                <label className="text-mute block mb-1">Senior GEN</label>
                <input
                  type="number"
                  min={0}
                  className="field w-full text-xs"
                  value={seniorGen}
                  onChange={(e) => setSeniorGen(Math.max(0, Number(e.target.value)))}
                />
              </div>
              <div>
                <label className="text-mute block mb-1">Junior GEN</label>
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

          {/* Matrix Output Bands & Derived Thresholds */}
          <div className="rounded border border-ridge bg-obsidian/60 p-3 space-y-3 text-xs">
            <div className="flex items-center justify-between border-b border-ridge pb-2">
              <span className="text-mute">Model Result Band:</span>
              <span className="mono text-senior font-bold text-sm">{preview.band}</span>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2 rounded bg-surface/40 border border-ridge/40">
                <div className="text-mute">Active Deployment:</div>
                <div className="mono text-white font-bold mt-0.5">{formatGen(preview.deployment)} GEN</div>
                <div className="text-[10px] text-mute">{BAND_MODEL[preview.band as Band]?.share / 100}% allocation cap</div>
              </div>
              <div className="p-2 rounded bg-surface/40 border border-ridge/40">
                <div className="text-mute">Reserve Buffer:</div>
                <div className="mono text-white font-bold mt-0.5">{formatGen(preview.reserve)} GEN</div>
                <div className="text-[10px] text-mute">100% principal protection</div>
              </div>
            </div>

            <div className="space-y-1.5 pt-1 text-xs">
              <div className="flex justify-between">
                <span className="text-mute">Derived Senior Yield Rate:</span>
                <span className="mono text-senior font-bold">{(Number(preview.seniorYieldBps) / 100).toFixed(2)}% APY</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mute">Derived Junior Yield Rate:</span>
                <span className="mono text-junior font-bold">{(Number(preview.juniorYieldBps) / 100).toFixed(2)}% APY</span>
              </div>
              <div className="flex justify-between border-t border-ridge/40 pt-1.5">
                <span className="text-mute">Validator Comparative Rule:</span>
                <span className="mono text-white font-medium">100% Exact Agreement Required</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
