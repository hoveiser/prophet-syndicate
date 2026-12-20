export interface GridPositionState {
  epoch_id?: string;
  market_id?: string;
  routed_side?: string;
  pgt_deployed?: string;
  senior_routed_pgt?: string;
  junior_routed_pgt?: string;
  allocation_bps?: string;
  senior_allocation_bps?: string;
  junior_allocation_bps?: string;
  sentinel_round_id?: string;
  sentinel_authenticity_bps?: string;
  sentinel_calibrated_prob_bps?: string;
  sentinel_brier_bps?: string;
  pre_trade_grid_pgt_balance?: string;
  claim_initiated?: boolean;
  pre_claim_grid_pgt_balance?: string;
  expected_payout_cap?: string;
  verified_grid_return_pgt?: string;
  reconciled?: boolean;
  claim_mode?: string;
}

export interface EpochState {
  epoch_id: string;
  market_id: string;
  status: string;
  phase: string;
  proposed_by?: string;
  subscription_close_epoch: string;
  rebalance_challenge_deadline_epoch: string;
  rebalance_timeout_epoch: string;
  routing_band: string;
  routing_mode: string;
  routed_side: string;
  allocation_bps: string;
  senior_allocation_bps?: string;
  junior_allocation_bps?: string;
  vol_regime_bps: string;
  quantized_volatility_baseline_bps: string;
  quantized_tail_risk_bps: string;
  derived_active_deployment_amount: string;
  derived_senior_reserve_buffer: string;
  unrouted_senior_pgt: string;
  unrouted_junior_pgt: string;
  derived_senior_yield_bps: string;
  derived_junior_yield_bps: string;
  senior_commit_wei: string;
  junior_commit_wei: string;
  settled_senior_pgt: string;
  settled_junior_pgt: string;
  challenge_count: string;
  sentinel_round_id: string;
  sentinel_authenticity_bps: string;
  sentinel_calibrated_prob_bps: string;
  sentinel_brier_bps?: string;
  sentinel_verified_count: string;
  sentinel_synced_at?: string;
  sentinel_synced: boolean;
  grid_position_deployed: boolean;
  grid_position_reconciled: boolean;
  grid_reconciled_pgt: string;
  grid_position?: GridPositionState;
}

export interface PgtAccounting {
  idle_senior_pgt: string;
  idle_junior_pgt: string;
  epoch_locked_pgt: string;
  epoch_unclaimed_settled_pgt: string;
  entitled_pgt_total: string;
  cumulative_pgt_reconciled: string;
  cumulative_pgt_withdrawn: string;
  expected_grid_pgt_balance?: string;
}

export interface PublicTelemetry {
  unique_depositors: string;
  depositor_addresses: string[];
  total_epochs: string;
  routed_positions_count: string;
  reconciled_epochs_count: string;
}

export interface Summary {
  ok: boolean;
  checks: Record<string, boolean>;
  clock_epoch: string;
  epochs: EpochState[];
  native_custody_balance: string;
  native_emitted_to_grid: string;
  partition: Record<string, string>;
  pgt_accounting: PgtAccounting;
  telemetry?: PublicTelemetry;
  epoch_count: string;
  prophet_grid_address: string;
  prophet_sentinel_address: string;
  linked_prophet_grid_address: string;
  linked_probe_status: string;
  sentinel_probe_status: string;
  macro_feed_url: string;
  market_depth_url: string;
  runner_pin: string;
  principle: string;
  limits: Record<string, string>;
}

export interface HolderAccounting {
  account: string;
  idle_senior_principal_pgt: string;
  idle_junior_principal_pgt: string;
  entitled_pgt_balance: string;
  active_epoch_senior_pgt: string;
  active_epoch_junior_pgt: string;
  active_epoch_settled: boolean;
  claimable_wei: string;
  locked_bond_wei: string;
  last_rejection: string;
  active_epoch: EpochState | Record<string, never>;
}

export type Desk = "IDLE" | "LOCAL" | "INJECTED";
