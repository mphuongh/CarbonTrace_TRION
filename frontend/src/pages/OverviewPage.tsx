import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Flame,
  FolderKanban,
  Leaf,
  Server,
  ShieldCheck,
} from "lucide-react";
import type { DashboardResponse } from "../types";
import { DataOriginBadge, EventBadge } from "../components/Badge";

const STATUS_COLORS: Record<string, string> = {
  Approved: "#059669",
  Pending: "#d97706",
};

export function OverviewPage({
  data,
  loading,
  onNavigate,
}: {
  data: DashboardResponse | null;
  loading: boolean;
  onNavigate: (tab: string) => void;
}) {
  if (loading && !data) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-20 rounded-2xl bg-white border border-slate-200" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 rounded-2xl bg-white border border-slate-200" />
          ))}
        </div>
        <div className="h-80 rounded-2xl bg-white border border-slate-200" />
      </div>
    );
  }

  const totals = data?.totals ?? {
    total_projects: 0,
    pending_projects: 0,
    approved_projects: 0,
    total_issued: 0,
    total_retired: 0,
    total_remaining: 0,
  };
  const projects = data?.projects ?? [];
  const recentTxs = data?.recent_transactions ?? [];
  const chain = data?.chain_status;

  const retiredPct =
    totals.total_issued > 0
      ? ((totals.total_retired / totals.total_issued) * 100).toFixed(1)
      : "0.0";

  const chartData = projects.map((p) => ({
    name: `#${p.project_id} ${p.name.split(" ").slice(0, 2).join(" ")}`,
    Issued: p.issued,
    Retired: p.retired,
    Remaining: p.remaining,
  }));

  const statusData = [
    { name: "Approved", value: totals.approved_projects },
    { name: "Pending", value: totals.pending_projects },
  ].filter((d) => d.value > 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Overview Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Authoritative registry supply and project metrics read directly from{" "}
            <code className="rounded-md bg-slate-100 px-1.5 py-0.5 text-xs font-mono text-slate-700">
              CarbonTrace.vy
            </code>{" "}
            on Anvil.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <DataOriginBadge origin="live" />
          <button
            onClick={() => onNavigate("lifecycle")}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 transition-all"
          >
            Execute Lifecycle Tx
            <ArrowUpRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* 4 Primary KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs hover:border-slate-300/80 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Registered Projects
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-700">
              <FolderKanban className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold tracking-tight text-slate-900 tabular-nums">
            {totals.total_projects}
          </div>
          <div className="mt-2 flex items-center gap-2 text-xs">
            <span className="inline-flex items-center rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
              {totals.approved_projects} approved
            </span>
            <span className="inline-flex items-center rounded-md bg-amber-50 px-2 py-0.5 font-medium text-amber-700">
              {totals.pending_projects} pending
            </span>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs hover:border-slate-300/80 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Issued Credits
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
              <Leaf className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold tracking-tight text-slate-900 tabular-nums">
            {totals.total_issued.toLocaleString()}
          </div>
          <div className="mt-2 text-xs text-slate-500">
            Cumulative <span className="font-medium text-slate-700">tCO2e</span> minted on-chain
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs hover:border-slate-300/80 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Retired Credits
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
              <Flame className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold tracking-tight text-slate-900 tabular-nums">
            {totals.total_retired.toLocaleString()}
          </div>
          <div className="mt-2 text-xs text-slate-500">
            <span className="font-semibold text-amber-700">{retiredPct}%</span> of issued supply
            burned
          </div>
        </div>

        <div className="rounded-2xl border border-emerald-200/80 bg-gradient-to-br from-emerald-50/60 to-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-emerald-800">
              Remaining Supply
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
              <ShieldCheck className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold tracking-tight text-emerald-800 tabular-nums">
            {totals.total_remaining.toLocaleString()}
          </div>
          <div className="mt-2 text-xs text-emerald-700/80">
            Active circulating tCO2e
          </div>
        </div>
      </div>

      {/* Network Status Strip */}
      <div className="rounded-2xl border border-slate-200/90 bg-white px-5 py-3.5 shadow-xs flex flex-wrap items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <Server className="h-4 w-4" />
          </div>
          <div>
            <div className="font-semibold text-slate-900 flex items-center gap-2">
              Local EVM Node Status:
              {chain?.connected ? (
                <span className="inline-flex items-center gap-1 text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Anvil Ready
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-rose-700">
                  <Clock className="h-3.5 w-3.5" />
                  Offline
                </span>
              )}
            </div>
            <div className="text-slate-500 font-mono">
              RPC: {chain?.rpc_url || "http://127.0.0.1:8545"} · Chain ID: {chain?.chain_id ?? 31337} ·
              Latest Block: #{chain?.block_number ?? "—"}
            </div>
          </div>
        </div>
        <button
          onClick={() => onNavigate("registry")}
          className="text-xs font-semibold text-emerald-700 hover:text-emerald-800"
        >
          Manage Projects →
        </button>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Issuance vs. Retirement by Project
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Live contract state read via <code className="font-mono">readProject(id)</code>
              </p>
            </div>
          </div>
          {chartData.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              No projects registered on-chain yet.
            </div>
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 12, fill: "#475569" }}
                    axisLine={{ stroke: "#e2e8f0" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 12, fill: "#475569" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "#f8fafc" }}
                    contentStyle={{
                      borderRadius: "0.75rem",
                      borderColor: "#e2e8f0",
                      boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
                  <Bar dataKey="Issued" fill="#059669" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Retired" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Remaining" fill="#0284c7" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs flex flex-col">
          <h2 className="text-base font-bold text-slate-900">
            Project Status Distribution
          </h2>
          <p className="text-xs text-slate-500 mt-0.5 mb-2">
            Pending projects require Verifier approval before issuance.
          </p>
          <div className="relative flex-1 min-h-[220px]">
            {statusData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-slate-400">
                No project data
              </div>
            ) : (
              <>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={statusData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="48%"
                      innerRadius={58}
                      outerRadius={84}
                      paddingAngle={5}
                    >
                      {statusData.map((entry) => (
                        <Cell
                          key={entry.name}
                          fill={STATUS_COLORS[entry.name] || "#64748b"}
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-6">
                  <span className="text-2xl font-bold text-slate-900 tabular-nums">
                    {totals.total_projects}
                  </span>
                  <span className="text-[11px] font-medium text-slate-400">Projects</span>
                </div>
              </>
            )}
          </div>
          <div className="mt-3 rounded-xl bg-slate-50 border border-slate-200/60 p-3 text-[11px] leading-relaxed text-slate-600">
            <strong className="text-slate-800">Research Notice:</strong> Tokens represent simulated
            educational credits on local Anvil EVM and are not legally certified offsets.
          </div>
        </div>
      </div>

      {/* Recent Blockchain Transactions */}
      <div className="rounded-2xl border border-slate-200/90 bg-white shadow-xs overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Activity className="h-4 w-4 text-emerald-600" />
            <h2 className="text-base font-bold text-slate-900">
              Recent Blockchain Transactions
            </h2>
            <DataOriginBadge origin="indexed" />
          </div>
          <button
            onClick={() => onNavigate("explorer")}
            className="text-xs font-semibold text-emerald-700 hover:text-emerald-800"
          >
            View all in Explorer →
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-6 py-3">Tx Hash</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3 text-right">Amount / Quota</th>
                <th className="px-4 py-3 text-right">Gas Used</th>
                <th className="px-6 py-3 text-right">Block</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recentTxs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-10 text-center text-slate-400">
                    No transactions indexed yet.
                  </td>
                </tr>
              ) : (
                recentTxs.map((tx) => (
                  <tr key={tx.tx_hash} className="hover:bg-slate-50/80 transition-colors">
                    <td className="px-6 py-3.5 font-mono text-xs text-slate-600">
                      {tx.tx_hash.slice(0, 12)}…{tx.tx_hash.slice(-6)}
                    </td>
                    <td className="px-4 py-3.5">
                      <EventBadge name={tx.primary_event} />
                    </td>
                    <td className="px-4 py-3.5 text-xs font-medium text-slate-700">
                      {tx.actor_label}
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs font-semibold text-slate-700">
                      {tx.project_id ? `#${tx.project_id}` : "—"}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono text-xs tabular-nums text-slate-800">
                      {tx.amount !== null ? tx.amount.toLocaleString() : "—"}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono text-xs tabular-nums text-slate-600">
                      {tx.gas_used.toLocaleString()}
                    </td>
                    <td className="px-6 py-3.5 text-right font-mono text-xs tabular-nums text-slate-500">
                      #{tx.block_number}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
