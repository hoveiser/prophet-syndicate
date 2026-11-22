export interface EpochState {
  epoch_id: string;
  status: string;
  phase: string;
  proposed_by?: string;
  subscription_close_epoch: string;
  rebalance_challenge_deadline_epoch: string;
  rebalance_timeout_epoch: string;
  routing_band: string;
  quantized_volatility_baseline_bps: string;
  quantized_tail_risk_bps: string;
  derived_active_deployment_amount: string;
  derived_senior_reserve_buffer: string;
  derived_senior_yield_bps: string;
  derived_junior_yield_bps: string;
  senior_commit_wei: string;
  junior_commit_wei: string;
  senior_floor_wei: string;
  challenge_count: string;
  sentinel_round_id?: string;
  sentinel_authenticity_bps?: string;
  sentinel_calibrated_prob_bps?: string;
  grid_position_deployed?: string | boolean;
  grid_market_id?: string;
  grid_side?: string;
  grid_deployed_amount?: string;
  grid_position_reconciled?: string | boolean;
  grid_reconciled_pgt?: string;
}

export interface Summary {
  ok: boolean;
  checks: Record<string, boolean>;
  clock_epoch: string;
  epochs: EpochState[];
  partition: Record<string, string>;
  native_custody_balance: string;
  vault_custody_balance: string;
  pst_total_supply: string;
  cumulative_pgt_reconciled?: string;
  cumulative_pgt_withdrawn?: string;
  pending_pgt?: string;
  epoch_count: string;
  vm_account_balance_wei: string;
  reserved_liability_wei: string;
  unfunded_floor_wei: string;
  prophet_grid_address?: string;
  prophet_sentinel_address?: string;
  linked_prophet_grid_address: string;
  linked_probe_status: string;
  sentinel_probe_status?: string;
  macro_feed_url: string;
  market_depth_url: string;
  runner_pin: string;
  principle: string;
  limits: Record<string, string>;
}

export interface Position {
  account: string;
  senior_principal_wei: string;
  junior_principal_wei: string;
  pst_balance_wei: string;
  claimable_wei: string;
  locked_bond_wei: string;
  last_rejection: string;
  active_epoch: EpochState | Record<string, never>;
}

export type Desk = "IDLE" | "LOCAL" | "INJECTED";
