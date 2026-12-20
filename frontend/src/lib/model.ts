import { BAND_MODEL, FULL_SCALE_BPS, GRID_STEP_BPS, TAIL_CEILINGS } from "../config";
import type { Band } from "../config";

export const GEN_DECIMALS = 18;

export function wei(value: string | bigint | number | undefined | null): bigint {
  if (value === undefined || value === null || value === "") return 0n;
  if (typeof value === "number") {
    if (!Number.isFinite(value) || value < 0) return 0n;
    return BigInt(Math.floor(value));
  }
  try {
    return BigInt(value);
  } catch {
    return 0n;
  }
}

export function safeWholeGen(value: number | string | undefined | null): bigint {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n) || n <= 0) return 0n;
  return BigInt(Math.floor(n));
}

export function formatGen(value: string | bigint, digits = 3): string {
  const raw = wei(value);
  const whole = raw / 10n ** 18n;
  const fraction = (raw % 10n ** 18n) / 10n ** BigInt(18 - Math.max(0, digits));
  if (digits <= 0) return `${whole.toString()}`;
  const pad = fraction.toString().padStart(digits, "0");
  return `${whole.toString()}.${pad}`;
}

export function bps(value: string | bigint, digits = 2): string {
  const raw = wei(value);
  const percent = raw / 100n;
  const rest = (raw % 100n) * 10n ** BigInt(digits) / 100n;
  return `${percent.toString()}.${rest.toString().padStart(digits, "0")}`;
}

/** The integer grid used inside the intelligent contract. */
export function snapGrid(valueBps: bigint): bigint {
  if (valueBps < 0n || valueBps > FULL_SCALE_BPS) return -1n;
  const stepped = ((valueBps + GRID_STEP_BPS / 2n) / GRID_STEP_BPS) * GRID_STEP_BPS;
  return stepped > FULL_SCALE_BPS ? FULL_SCALE_BPS : stepped;
}

export function bandForTail(tailBps: number): Band {
  if (tailBps <= TAIL_CEILINGS[0]) return "HIGH_CONVICTION_DEPLOYMENT";
  if (tailBps <= TAIL_CEILINGS[1]) return "BALANCED_HEDGE_ALLOCATION";
  if (tailBps <= TAIL_CEILINGS[2]) return "DEFENSIVE_COLLATERAL_BUFFER";
  return "CORRELATION_FREEZE_WITHDRAWAL";
}

export interface SentinelRoutingPreview {
  volRegimeBps: number;
  band: Band;
  routingMode: string;
  routedSide: "YES" | "NO" | "NONE";
  allocationBps: number;
  seniorAllocationBps: number;
  juniorAllocationBps: number;
  seniorRoutedPgt: bigint;
  juniorRoutedPgt: bigint;
  totalRoutedPgt: bigint;
  unroutedSeniorPgt: bigint;
  unroutedJuniorPgt: bigint;
  seniorYieldBps: bigint;
  juniorYieldBps: bigint;
}

/**
 * Exact client mirror of contract _compute_routing_plan(sentinel_auth_bps, sentinel_prob_bps, vol_regime_bps, senior_pool, junior_pool, sentinel_brier_bps).
 */
export function computeSentinelRoutingPlan(
  sentinelAuthBps: number,
  sentinelProbBps: number,
  volRegimeBps: number,
  seniorPool: bigint,
  juniorPool: bigint,
  sentinelBrierBps = -1,
): SentinelRoutingPreview {
  const vol = Math.max(0, Math.min(10000, Number(snapGrid(BigInt(volRegimeBps)))));
  const band = bandForTail(vol);
  const model = BAND_MODEL[band];
  const auth = Math.max(0, Math.min(10000, Math.floor(sentinelAuthBps)));
  const prob = Math.max(0, Math.min(10000, Math.floor(sentinelProbBps)));
  const brier = sentinelBrierBps < 0 ? auth : Math.max(0, Math.min(10000, Math.floor(sentinelBrierBps)));
  const effConf = Math.min(auth, brier);

  let routedSide: "YES" | "NO" | "NONE" = "NONE";
  let routingMode = "SENTINEL_DEFENSIVE_HOLD";
  let juniorAlloc = 0;
  let seniorAlloc = 0;

  if (effConf >= 5000 && !(prob > 4500 && prob < 5500) && model.share > 0) {
    routedSide = prob >= 5500 ? "YES" : "NO";
    const conv = Math.abs(prob - 5000) * 2;
    const rawAlloc = Math.floor((conv * effConf) / 10000);
    juniorAlloc = Math.floor(Math.min(model.share, rawAlloc) / 250) * 250;
    const seniorCap = Math.floor(Math.floor(model.share / 2) / 250) * 250;
    seniorAlloc = Math.floor(Math.min(seniorCap, Math.floor((rawAlloc * effConf) / 20000)) / 250) * 250;
    if (juniorAlloc <= 0 && seniorAlloc <= 0) {
      routedSide = "NONE";
      routingMode = "SENTINEL_DEFENSIVE_HOLD";
      juniorAlloc = 0;
      seniorAlloc = 0;
    } else {
      routingMode = `SENTINEL_ACTIVE_${routedSide}`;
    }
  }

  const seniorRoutedPgt = (seniorPool * BigInt(seniorAlloc)) / FULL_SCALE_BPS;
  const juniorRoutedPgt = (juniorPool * BigInt(juniorAlloc)) / FULL_SCALE_BPS;
  const totalRoutedPgt = seniorRoutedPgt + juniorRoutedPgt;
  const totalPool = seniorPool + juniorPool;
  const alloc = totalPool > 0n && totalRoutedPgt > 0n ? Number((totalRoutedPgt * FULL_SCALE_BPS) / totalPool) : juniorAlloc;
  const bonus = Math.min(model.bonusCap, Math.floor(vol / 4));
  const seniorYieldBps = totalRoutedPgt > 0n ? BigInt(Math.min(7500, model.floor + bonus)) : 0n;
  const juniorYieldBps = totalRoutedPgt > 0n ? BigInt(Math.min(7500, model.juniorBase + Math.floor(vol / 8))) : 0n;

  return {
    volRegimeBps: vol,
    band: juniorAlloc === 0 && seniorAlloc === 0 ? "CORRELATION_FREEZE_WITHDRAWAL" : band,
    routingMode,
    routedSide,
    allocationBps: alloc,
    seniorAllocationBps: seniorAlloc,
    juniorAllocationBps: juniorAlloc,
    seniorRoutedPgt,
    juniorRoutedPgt,
    totalRoutedPgt,
    unroutedSeniorPgt: seniorPool - seniorRoutedPgt,
    unroutedJuniorPgt: juniorPool - juniorRoutedPgt,
    seniorYieldBps,
    juniorYieldBps,
  };
}

export function countdown(targetEpoch: string, clockEpoch: string): string {
  const remaining = wei(targetEpoch) - wei(clockEpoch);
  if (remaining <= 0n) return "CLOSED";
  const seconds = Number(remaining);
  const minutes = Math.floor(seconds / 60);
  const secondsRest = seconds % 60;
  return minutes >= 60
    ? `${Math.floor(minutes / 60)}h ${minutes % 60}m`
    : `${minutes}m ${String(secondsRest).padStart(2, "0")}s`;
}

export function shortAddress(address: string): string {
  if (!address || address.length < 14) return address || "0x0000";
  return `${address.slice(0, 8)}...${address.slice(-6)}`;
}

export function percentOf(part: bigint, total: bigint): string {
  if (total <= 0n) return "0.0";
  const scaled = (part * 1000n) / total;
  return `${(scaled / 10n).toString()}.${(scaled % 10n).toString()}`;
}
