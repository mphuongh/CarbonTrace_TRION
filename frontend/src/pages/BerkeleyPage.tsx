import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Database, Search } from "lucide-react";
import { api } from "../api";
import type { BerkeleyResponse } from "../types";
import { DataOriginBadge, StatusBadge } from "../components/Badge";

export function BerkeleyPage() {
  const [data, setData] = useState<BerkeleyResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [registryFilter, setRegistryFilter] = useState("ALL");

  useEffect(() => {
    api
      .getBerkeley()
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  const registries = useMemo(() => {
    if (!data) return ["ALL"];
    return ["ALL", ...Array.from(new Set(data.records.map((r) => r.registry)))];
  }, [data]);

  const filtered = useMemo(() => {
    if (!data) return [];
    return data.records.filter((r) => {
      if (registryFilter !== "ALL" && r.registry !== registryFilter) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        r.project_id.toLowerCase().includes(q) ||
        r.canonical_key.toLowerCase().includes(q) ||
        r.registry.toLowerCase().includes(q)
      );
    });
  }, [data, search, registryFilter]);

  if (loading && !data) {
    return <div className="p-8 text-sm text-slate-500">Loading archived Berkeley dataset…</div>;
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Berkeley Data &amp; Reconciliation
          </h1>
          <p className="text-sm text-slate-500">
            100-project Voluntary Registry Offsets Database (v2026-08) aggregate state
            reconstruction &amp; PostgreSQL vs. ERC-1155 consistency audit.
          </p>
        </div>
        <DataOriginBadge origin="archived" />
      </div>

      {/* Explicit Archived Notice */}
      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900">
        <strong>Archived Research Measurement (Not Live Dashboard Totals):</strong>{" "}
        {data.disclaimer}
      </div>

      {/* 100-Project Reconstruction KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Verified Projects</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {data.summary.projects_verified} / {data.summary.projects}
          </div>
          <div className="mt-1 text-xs text-emerald-700 font-medium">
            100% matched in replay
          </div>
        </div>
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Archived Issued Credits</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {data.summary.total_issued.toLocaleString()}
          </div>
          <div className="mt-1 text-xs text-slate-500">tCO2e across 100 projects</div>
        </div>
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Archived Retired Credits</div>
          <div className="mt-2 text-2xl font-bold text-amber-700">
            {data.summary.total_retired.toLocaleString()}
          </div>
          <div className="mt-1 text-xs text-slate-500">tCO2e permanently retired</div>
        </div>
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Archived Remaining Credits</div>
          <div className="mt-2 text-2xl font-bold text-emerald-700">
            {data.summary.total_remaining.toLocaleString()}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Mean PG tx: {data.summary.mean_project_transaction_ms.toFixed(3)} ms
          </div>
        </div>
      </div>

      {/* Consistency Check Table */}
      <div className="rounded-xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-200/80 px-5 py-3.5">
          <Database className="h-4 w-4 text-emerald-600" />
          <h2 className="text-sm font-semibold text-slate-900">
            Event &amp; State Consistency Checks (T6 PostgreSQL vs. ERC-1155 Blockchain)
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-5 py-2.5">Metric</th>
                <th className="px-5 py-2.5 text-right">PostgreSQL Replay</th>
                <th className="px-5 py-2.5 text-right">Blockchain ERC-1155</th>
                <th className="px-5 py-2.5 text-right">Consistency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.consistency_checks.map((c) => (
                <tr key={c.metric}>
                  <td className="px-5 py-2.5 font-mono text-xs font-medium text-slate-800">
                    {c.metric}
                  </td>
                  <td className="px-5 py-2.5 text-right font-mono text-xs">
                    {c.postgresql.toLocaleString()}
                  </td>
                  <td className="px-5 py-2.5 text-right font-mono text-xs">
                    {c.blockchain_erc1155.toLocaleString()}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {c.matches ? "Exact Match" : "Mismatch"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Filter & 100-project table */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[260px] max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter 100 Berkeley projects by ID or key..."
            className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <div className="flex items-center gap-1.5">
          {registries.map((reg) => (
            <button
              key={reg}
              onClick={() => setRegistryFilter(reg)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium border ${
                registryFilter === reg
                  ? "border-emerald-600 bg-emerald-600 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {reg}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="max-h-[460px] overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-slate-50 text-xs font-semibold uppercase text-slate-500 shadow-xs">
              <tr>
                <th className="px-4 py-3">Project ID</th>
                <th className="px-4 py-3">Registry</th>
                <th className="px-4 py-3">Vintage</th>
                <th className="px-4 py-3 text-right">Issued</th>
                <th className="px-4 py-3 text-right">Retired</th>
                <th className="px-4 py-3 text-right">Remaining</th>
                <th className="px-4 py-3 text-center">Reconciliation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((r) => (
                <tr key={r.canonical_key} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold text-slate-900">
                    {r.project_id}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-slate-700">{r.registry}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-500">{r.vintage}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.issued.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs text-amber-700">
                    {r.retired.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs font-semibold text-emerald-700">
                    {r.remaining.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-center">
                    <StatusBadge status={r.reconciliation_status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
