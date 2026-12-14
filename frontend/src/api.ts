import type {
  BenchmarkResponse,
  BerkeleyResponse,
  ContractInfo,
  DashboardResponse,
  IndexedEvent,
  ProjectRecord,
  TxResult,
} from "./types";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getContract: () => request<ContractInfo>("/api/contract"),
  getDashboard: () => request<DashboardResponse>("/api/dashboard"),
  getProjects: () =>
    request<{ data_origin: string; projects: ProjectRecord[] }>("/api/projects"),
  getProjectDetail: (projectId: number) =>
    request<{ data_origin: string; project: ProjectRecord; events: IndexedEvent[] }>(
      `/api/projects/${projectId}`
    ),
  getEvents: (params?: {
    project_id?: number;
    tx_hash?: string;
    token_id?: string;
    event_type?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.project_id) q.set("project_id", String(params.project_id));
    if (params?.tx_hash) q.set("tx_hash", params.tx_hash);
    if (params?.token_id) q.set("token_id", params.token_id);
    if (params?.event_type && params.event_type !== "ALL")
      q.set("event_type", params.event_type);
    const qs = q.toString();
    return request<{ data_origin: string; count: number; events: IndexedEvent[] }>(
      `/api/events${qs ? `?${qs}` : ""}`
    );
  },
  registerProject: (body: {
    actor_id: string;
    project_id: number;
    source_label: string;
    name?: string;
  }) => request<TxResult>("/api/tx/register", { method: "POST", body: JSON.stringify(body) }),
  approveProject: (body: { actor_id: string; project_id: number; quota: number }) =>
    request<TxResult>("/api/tx/approve", { method: "POST", body: JSON.stringify(body) }),
  issueCredits: (body: {
    actor_id: string;
    project_id: number;
    token_id: number;
    amount: number;
    replay_label: string;
  }) => request<TxResult>("/api/tx/issue", { method: "POST", body: JSON.stringify(body) }),
  transferCredits: (body: {
    actor_id: string;
    from_address: string;
    to_address: string;
    token_id: number;
    amount: number;
  }) => request<TxResult>("/api/tx/transfer", { method: "POST", body: JSON.stringify(body) }),
  retireCredits: (body: {
    actor_id: string;
    token_id: number;
    amount: number;
    replay_label: string;
  }) => request<TxResult>("/api/tx/retire", { method: "POST", body: JSON.stringify(body) }),
  resetDemo: () => request<{ status: string }>("/api/demo/reset", { method: "POST" }),
  getBerkeley: () => request<BerkeleyResponse>("/api/research/berkeley"),
  getBenchmarks: () => request<BenchmarkResponse>("/api/research/benchmarks"),
};
