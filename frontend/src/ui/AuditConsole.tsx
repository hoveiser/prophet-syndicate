import { useState } from "react";
import { BAND_SHORT, EXPLORER_URL, GEN, PHASE_LABEL } from "../config";
import type { DeskHandle } from "../lib/chain";
import { countdown, formatGen, safeWholeGen, shortAddress, wei } from "../lib/model";
import type { EpochState, Summary } from "../types";

type Act = (label: string, functionName: string, args?: unknown[], valueWei?: bigint) => Promise<void>;

interface Props {
  summary: Summary | null;
  desk: DeskHandle | null;
  busy: string;
  intakeEpoch: EpochState | null;
  onAct: Act;
  minSubscription: bigint;
  routingBond: bigint;
}

const BAND_TONE: Record<string, string> = {
  HIGH_CONVICTION_DEPLOYMENT: "text-junior border-junior/40",
  BALANCED_HEDGE_ALLOCATION: "text-senior border-senior/40",
  DEFENSIVE_COLLATERAL_BUFFER: "text-rebalance border-rebalance/40",
  CORRELATION_FREEZE_WITHDRAWAL: "text-rose border-rose/40",
};

export function AuditConsole({ summary, desk, busy, intakeEpoch, onAct, minSubscription, routingBond }: Props) {
  const [seniorStake, setSeniorStake] = useState(2);
  const [juniorStake, setJuniorStake] = useState(1);
  const [depthReference, setDepthReference] = useState("1000000");
  const [marketIdInput, setMarketIdInput] = useState("19");
  const epochs = summary?.epochs ?? [];
  const writable = Boolean(desk?.writable);
  const pgtTotal = wei(summary?.pgt_accounting?.idle_senior_pgt) + wei(summary?.pgt_accounting?.idle_junior_pgt) + wei(summary?.pgt_accounting?.epoch_locked_pgt);
  const wallClock = Math.floor(Date.now() / 1000);

  return (
    <section className="pane">
      <div className="pane-head">
        <div>
          <div className="pane-title">Epoch Lifecycle Audit & Waterfall Settlement Console</div>
          <div className="mono text-[11px] text-mute">
            sentinel-gated consensus routing, grid claim verification, and holder entitlement distribution
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="tag">{epochs.length} epochs</span>
          <span className={`tag ${writable ? "text-senior border-senior/40" : ""}`}>
            {writable ? `signing ${shortAddress(desk?.address ?? "")}` : "read only"}
          </span>
        </div>
      </div>

      <div className="grid gap-4 px-4 py-4 lg:grid-cols-[1.25fr_0.75fr]">
        <div className="space-y-3">
          {epochs.length === 0 ? (
            <div className="mono text-[12px] text-mute">no routing epochs yet, propose the first intake window</div>
          ) : null}
          {epochs.map((row) => (
            <article key={row.epoch_id} className="rounded border border-ridge bg-obsidian p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="mono text-[12px] text-white">epoch {row.epoch_id} (mkt #{row.market_id})</span>
                  <span className={`tag ${BAND_TONE[row.routing_band] ?? ""}`}>
                    {BAND_SHORT[row.routing_band] ?? "awaiting consensus"}
                  </span>
                  <span className="tag">{PHASE_LABEL[row.phase] ?? row.phase}</span>
                </div>
                <div className="mono text-[11px] text-mute">
                  closes {countdown(row.subscription_close_epoch, String(wallClock))} / timeout{" "}
                  {countdown(row.rebalance_timeout_epoch, String(wallClock))}
                </div>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 md:grid-cols-4">
                <Field label="sentinel mode" value={row.routing_mode || "UNSYNCED"} />
                <Field label="side / alloc" value={`${row.routed_side || "NONE"} (${Number(row.allocation_bps || "0") / 100}%)`} />
                <Field label="deployed PGT" value={`${formatGen(row.derived_active_deployment_amount, 4)}`} />
                <Field label="unrouted PGT" value={`${formatGen(row.derived_senior_reserve_buffer, 4)}`} />
                <Field label="senior commit" value={`${formatGen(row.senior_commit_wei)} PGT`} />
                <Field label="junior commit" value={`${formatGen(row.junior_commit_wei)} PGT`} />
                <Field label="settled senior" value={`${formatGen(row.settled_senior_pgt)} PGT`} />
                <Field label="settled junior" value={`${formatGen(row.settled_junior_pgt)} PGT`} />
              </div>

              <div className="mt-3 flex flex-wrap gap-2">
                {row.phase === "AWAITING_CONSENSUS_AUDIT" && row.sentinel_synced ? (
                  <button
                    className="action-warn"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("execute epoch routing", "execute_epoch_routing", [row.epoch_id])}
                  >
                    execute epoch routing
                  </button>
                ) : null}
                {row.phase === "CHALLENGE_WINDOW_OPEN" ? (
                  <button
                    className="action-warn"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("routing challenge", "challenge_routing_allocation_payable", [row.epoch_id], routingBond * 2n)}
                  >
                    challenge ({formatGen(routingBond * 2n)} GEN)
                  </button>
                ) : null}
                {row.status === "FINALIZED" && !row.grid_position?.claim_initiated && wei(row.derived_active_deployment_amount) > 0n ? (
                  <button
                    className="action"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("initiate grid claim", "initiate_grid_claim", [row.epoch_id])}
                  >
                    initiate grid claim
                  </button>
                ) : null}
                {row.status === "FINALIZED" && row.grid_position?.claim_initiated && !row.grid_position?.reconciled ? (
                  <button
                    className="action"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("reconcile settlement", "reconcile_grid_settlement", [row.epoch_id])}
                  >
                    reconcile grid settlement
                  </button>
                ) : null}
                {(row.status === "SETTLED" || row.status === "REFUNDABLE_ZERO_UTILIZATION") ? (
                  <button
                    className="action"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("claim entitlement", "claim_epoch_entitlement", [row.epoch_id])}
                  >
                    claim holder entitlement
                  </button>
                ) : null}
                {row.phase === "PRINCIPAL_REFUND_OPEN" && !row.grid_position_deployed ? (
                  <button
                    className="action"
                    disabled={!writable || Boolean(busy)}
                    onClick={() => void onAct("principal refund", "claim_epoch_principal_refund", [row.epoch_id])}
                  >
                    claim 100% principal refund
                  </button>
                ) : null}
                <a className="mono text-[11px] text-junior self-center" href={EXPLORER_URL} target="_blank" rel="noreferrer">
                  explorer
                </a>
              </div>
            </article>
          ))}
        </div>

        <div className="space-y-3">
          <div className="rounded border border-ridge bg-obsidian p-3">
            <div className="label">open intake window</div>
            <div className="mono mt-1 text-[12px] text-white">
              {intakeEpoch ? `epoch ${intakeEpoch.epoch_id} closes in ${countdown(intakeEpoch.subscription_close_epoch, String(wallClock))}` : "none"}
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <label className="block">
                <span className="label">senior GEN</span>
                <input className="field mt-1" type="number" min={0} value={seniorStake} onChange={(e) => setSeniorStake(Math.max(0, Number(e.target.value)))} />
              </label>
              <label className="block">
                <span className="label">junior GEN</span>
                <input className="field mt-1" type="number" min={0} value={juniorStake} onChange={(e) => setJuniorStake(Math.max(0, Number(e.target.value)))} />
              </label>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <button
                className="action"
                disabled={!writable || !intakeEpoch || safeWholeGen(seniorStake) * GEN < minSubscription || Boolean(busy)}
                onClick={() => void onAct("senior subscription", "subscribe_senior_tranche_payable", [], safeWholeGen(seniorStake) * GEN)}
              >
                fund senior tranche
              </button>
              <button
                className="action-junior"
                disabled={!writable || !intakeEpoch || safeWholeGen(juniorStake) * GEN < minSubscription || Boolean(busy)}
                onClick={() => void onAct("junior subscription", "subscribe_junior_tranche_payable", [], safeWholeGen(juniorStake) * GEN)}
              >
                fund junior sleeve
              </button>
            </div>
          </div>

          <div className="rounded border border-ridge bg-obsidian p-3">
            <div className="label">propose next routing epoch</div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <label className="block">
                <span className="label">depth ref units</span>
                <input className="field mt-1" value={depthReference} onChange={(e) => setDepthReference(e.target.value.replace(/[^0-9]/g, ""))} />
              </label>
              <label className="block">
                <span className="label">Grid market ID</span>
                <input className="field mt-1" value={marketIdInput} onChange={(e) => setMarketIdInput(e.target.value.replace(/[^0-9]/g, ""))} />
              </label>
            </div>
            <button
              className="action mt-2 w-full"
              disabled={!writable || intakeEpoch !== null || Boolean(busy)}
              onClick={() => void onAct("propose epoch", "propose_routing_epoch_payable", [wei(depthReference || "1000000"), marketIdInput || "17"], routingBond)}
            >
              lock bond {formatGen(routingBond)} GEN and open epoch
            </button>
          </div>

          <div className="rounded border border-ridge bg-obsidian p-3">
            <div className="label">custody & PGT invariants</div>
            {Object.entries(summary?.checks ?? {}).map(([name, value]) => (
              <div className="row" key={name}>
                <span className="mono text-[11px] text-mute">{name.replace(/_/g, " ")}</span>
                <span className={`mono text-[11px] ${value ? "text-senior" : "text-rose"}`}>{value ? "intact" : "broken"}</span>
              </div>
            ))}
            <div className="row">
              <span className="mono text-[11px] text-mute">total vault PGT</span>
              <span className="mono text-[11px] text-white">{formatGen(pgtTotal)} PGT</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="label">{label}</div>
      <div className="mono text-[12px] text-white">{value || "0"}</div>
    </div>
  );
}
