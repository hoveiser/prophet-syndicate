import { CONTRACT_ADDRESS, EXPLORER_URL, PROPHET_GRID_ADDRESS, PROPHET_SENTINEL_ADDRESS } from "../config";
import { formatGen, shortAddress, wei } from "../lib/model";
import type { Summary } from "../types";

interface Props {
  summary: Summary | null;
}

export function PublicTelemetryPanel({ summary }: Props) {
  const telemetry = summary?.telemetry;
  const pgt = summary?.pgt_accounting;
  const depositors = telemetry?.depositor_addresses ?? [];

  return (
    <section className="pane mb-5">
      <div className="pane-head">
        <div>
          <div className="pane-title">Public On-Chain Telemetry &amp; Analytics (Login-Free)</div>
          <div className="mono text-[11px] text-mute">
            verifiable studionet activity counters read directly from {shortAddress(CONTRACT_ADDRESS)} without wallet sign-in
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <a className="tag text-senior border-senior/40" href={EXPLORER_URL} target="_blank" rel="noreferrer">
            Syndicate Explorer
          </a>
          <a
            className="tag text-junior border-junior/40"
            href={`https://explorer-studio.genlayer.com/address/${PROPHET_SENTINEL_ADDRESS}`}
            target="_blank"
            rel="noreferrer"
          >
            Sentinel Explorer
          </a>
          <a
            className="tag text-white border-ridge"
            href={`https://explorer-studio.genlayer.com/address/${PROPHET_GRID_ADDRESS}`}
            target="_blank"
            rel="noreferrer"
          >
            Grid Explorer
          </a>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 px-4 py-3 md:grid-cols-6">
        <Metric label="unique depositors" value={telemetry?.unique_depositors ?? String(depositors.length)} />
        <Metric label="total epochs" value={telemetry?.total_epochs ?? summary?.epoch_count ?? "0"} />
        <Metric label="routed positions" value={telemetry?.routed_positions_count ?? "0"} />
        <Metric label="reconciled epochs" value={telemetry?.reconciled_epochs_count ?? "0"} />
        <Metric label="total PGT reconciled" value={`${formatGen(wei(pgt?.cumulative_pgt_reconciled))} PGT`} />
        <Metric label="total PGT withdrawn" value={`${formatGen(wei(pgt?.cumulative_pgt_withdrawn))} PGT`} />
      </div>

      {depositors.length > 0 ? (
        <div className="border-t border-ridge px-4 py-2.5">
          <div className="label mb-1.5">active on-chain depositor addresses ({depositors.length})</div>
          <div className="flex flex-wrap gap-2">
            {depositors.map((addr) => (
              <a
                key={addr}
                href={`https://explorer-studio.genlayer.com/address/${addr}`}
                target="_blank"
                rel="noreferrer"
                className="mono rounded border border-ridge bg-obsidian px-2 py-1 text-[11px] text-senior hover:border-senior/60"
              >
                {shortAddress(addr)}
              </a>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-ridge bg-obsidian p-2.5">
      <div className="label">{label}</div>
      <div className="mono mt-1 text-sm font-bold text-white">{value}</div>
    </div>
  );
}
