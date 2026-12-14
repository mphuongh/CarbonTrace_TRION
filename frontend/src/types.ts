export interface DemoAccount {
  id: string;
  label: string;
  role: string;
  description: string;
  address: string;
}

export interface ContractInfo {
  contract_name: string;
  contract_address: string;
  deploy_block: number;
  chain_id: number;
  rpc_url: string;
  abi: readonly Record<string, unknown>[];
  demo_accounts: DemoAccount[];
}

export interface TokenHolder {
  address: string;
  label: string;
  balance: number;
}

export interface TokenSummary {
  token_id: string;
  token_supply: number;
  holders: TokenHolder[];
}

export interface ProjectRecord {
  project_id: number;
  name: string;
  registry: string;
  country: string;
  methodology: string;
  owner: string;
  owner_label: string;
  source_digest: string;
  status_code: number;
  status: "Absent" | "Pending" | "Approved" | "Unknown";
  quota: number;
  issued: number;
  retired: number;
  remaining: number;
  available_quota: number;
  tokens: TokenSummary[];
}

export interface ChainStatus {
  connected: boolean;
  rpc_url: string;
  chain_id: number;
  block_number: number | null;
  contract_address: string | null;
}

export interface DashboardTotals {
  total_projects: number;
  pending_projects: number;
  approved_projects: number;
  total_issued: number;
  total_retired: number;
  total_remaining: number;
}

export interface RecentTransaction {
  tx_hash: string;
  block_number: number;
  timestamp: number;
  actor: string;
  actor_label: string;
  gas_used: number;
  primary_event: string;
  events: string[];
  project_id: number | null;
  amount: number | null;
}

export interface DashboardResponse {
  data_origin?: string;
  chain_status: ChainStatus;
  totals: DashboardTotals;
  projects: ProjectRecord[];
  recent_transactions: RecentTransaction[];
}

export interface IndexedEvent {
  event: string;
  tx_hash: string;
  block_number: number;
  log_index: number;
  timestamp: number;
  actor: string;
  actor_label: string;
  project_id: number | null;
  token_id: string | null;
  amount: number | null;
  gas_used: number;
  args: Record<string, unknown>;
}

export interface TxResult {
  success: boolean;
  tx_hash: string;
  block_number: number;
  gas_used: number;
  actor_id: string;
  actor_address: string;
  actor_label: string;
  events: {
    event: string;
    log_index: number;
    args: Record<string, unknown>;
  }[];
  error: string | null;
}

export interface BerkeleyRecord {
  source_id: string;
  registry: string;
  project_id: string;
  canonical_key: string;
  token_id: string;
  vintage: number | string;
  source_status: string;
  issued: number;
  retired: number;
  remaining: number;
  unit: string;
  source_hash: string;
  issued_match: boolean;
  retired_match: boolean;
  remaining_match: boolean;
  reconciliation_status: string;
}

export interface BerkeleyResponse {
  data_origin: string;
  disclaimer: string;
  summary: {
    dataset: string;
    projects: number;
    projects_verified: number;
    audit_rows: number;
    total_issued: number;
    total_retired: number;
    total_remaining: number;
    mean_project_transaction_ms: number;
    median_project_transaction_ms: number;
    postgresql_version: string;
    note: string;
  };
  eligibility: Record<string, unknown>;
  consistency_checks: {
    metric: string;
    postgresql: number;
    blockchain_erc1155: number;
    matches: boolean;
  }[];
  records: BerkeleyRecord[];
}

export interface Week5LifecycleRow {
  design: string;
  credits: number;
  n_lifecycles: number;
  issue_gas: number;
  transfer_gas: number;
  retire_gas: number;
  lifecycle_gas: number;
  gas_per_credit: number;
  transactions: number;
  evidence_type: string;
}

export interface BenchmarkResponse {
  data_origin: string;
  disclaimer: string;
  week5_lifecycle_totals: Week5LifecycleRow[];
  t4_repeated_lifecycle: Record<string, number | string>[];
  t4_operation_statistics: Record<string, string>[];
  traceability_capabilities: {
    design: string;
    project_linkage: string;
    holder_tracking: string;
    retirement_tracking: string;
    individual_credit_identity: string;
  }[];
  block_gas_feasibility: {
    design: string;
    credits: number;
    operation: string;
    evidence_status: string;
    transaction_count: number;
    total_gas: number;
    gas_per_transaction: number;
    local_block_gas_limit: number;
    total_gas_over_block_limit_ratio: number;
    single_tx_assessment: string;
  }[];
  ablation_results: Record<string, string>[];
  research_findings: {
    finding_id: string;
    research_question: string;
    evidence: string;
    observed_result: string;
    classification: string;
    limitation: string;
  }[];
  large_workload_verdict: Record<string, unknown>;
}
