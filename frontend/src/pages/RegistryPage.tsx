import React, { useMemo, useState } from "react";
import {
  CheckCircle2,
  Eye,
  Plus,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";
import { api } from "../api";
import type { DemoAccount, ProjectRecord, TxResult } from "../types";
import { DataOriginBadge, StatusBadge } from "../components/Badge";
import { TxReceiptBanner } from "../components/TxReceiptBanner";

export function RegistryPage({
  projects,
  accounts,
  onRefresh,
}: {
  projects: ProjectRecord[];
  accounts: DemoAccount[];
  onRefresh: () => Promise<void>;
}) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "Pending" | "Approved">("ALL");
  const [selected, setSelected] = useState<ProjectRecord | null>(null);
  const [txResult, setTxResult] = useState<TxResult | null>(null);
  const [busy, setBusy] = useState(false);

  // Register modal state
  const [showRegister, setShowRegister] = useState(false);
  const [regActor, setRegActor] = useState("owner_a");
  const [regId, setRegId] = useState("104");
  const [regName, setRegName] = useState("Peatland Conservation Pilot");
  const [regSource, setRegSource] = useState("demo|VCS|104|Peatland-Conservation");

  // Quick approve state
  const [approveQuota, setApproveQuota] = useState("25000");
  const [approveActor, setApproveActor] = useState("verifier");

  const filtered = useMemo(() => {
    return projects.filter((p) => {
      if (statusFilter !== "ALL" && p.status !== statusFilter) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        String(p.project_id).includes(q) ||
        p.name.toLowerCase().includes(q) ||
        p.owner.toLowerCase().includes(q) ||
        p.owner_label.toLowerCase().includes(q) ||
        p.source_digest.toLowerCase().includes(q)
      );
    });
  }, [projects, search, statusFilter]);

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.registerProject({
        actor_id: regActor,
        project_id: Number(regId),
        source_label: regSource,
        name: regName,
      });
      setTxResult(res);
      if (res.success) {
        setShowRegister(false);
        await onRefresh();
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove(projectId: number) {
    setBusy(true);
    try {
      const res = await api.approveProject({
        actor_id: approveActor,
        project_id: projectId,
        quota: Number(approveQuota),
      });
      setTxResult(res);
      if (res.success) {
        await onRefresh();
        setSelected(null);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Project Registry
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Searchable on-chain project directory with role-gated Verifier approval and
            source digest provenance.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DataOriginBadge origin="live" />
          <button
            onClick={() => setShowRegister(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Register Project
          </button>
        </div>
      </div>

      <TxReceiptBanner result={txResult} onDismiss={() => setTxResult(null)} />

      {/* Role restriction callout */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-2xs flex items-start gap-3">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
          <ShieldAlert className="h-4 w-4" />
        </div>
        <div className="text-xs text-slate-600 space-y-1 leading-relaxed">
          <div className="font-semibold text-slate-900">
            On-Chain Role Enforcement (CarbonTrace.vy)
          </div>
          <p>
            Any account can call <code className="font-mono bg-slate-100 px-1 rounded">registerProject</code>{" "}
            (project starts as <strong>Pending</strong>). Only accounts with{" "}
            <code className="font-mono bg-slate-100 px-1 rounded">is_verifier == True</code> (Account #1)
            can call <code className="font-mono bg-slate-100 px-1 rounded">approveProject</code> to set the
            issuance quota. Unauthorized callers are reverted by the EVM with{" "}
            <code className="font-mono text-rose-700 bg-rose-50 px-1 rounded">"not verifier"</code>.
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by project ID, name, owner, or digest..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-10 pr-3 text-sm text-slate-900 placeholder:text-slate-400 shadow-2xs focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
          />
        </div>
        <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1 shadow-2xs">
          {(["ALL", "Approved", "Pending"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setStatusFilter(tab)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                statusFilter === tab
                  ? "bg-emerald-600 text-white shadow-2xs"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {/* Table — compact columns so all fit cleanly on 1280px */}
      <div className="rounded-2xl border border-slate-200/90 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50/90 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3.5">ID</th>
                <th className="px-3 py-3.5">Project &amp; Owner</th>
                <th className="px-3 py-3.5">Status</th>
                <th className="px-3 py-3.5 text-right">Quota</th>
                <th className="px-3 py-3.5 text-right">Issued</th>
                <th className="px-3 py-3.5 text-right">Retired</th>
                <th className="px-3 py-3.5 text-right">Remaining</th>
                <th className="px-3 py-3.5">Digest</th>
                <th className="px-4 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-slate-400">
                    No matching projects found.
                  </td>
                </tr>
              ) : (
                filtered.map((p) => {
                  const pct =
                    p.quota > 0 ? Math.min(100, Math.round((p.issued / p.quota) * 100)) : 0;
                  return (
                    <tr key={p.project_id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="px-4 py-3.5 font-mono text-xs font-bold text-slate-900">
                        #{p.project_id}
                      </td>
                      <td className="px-3 py-3.5">
                        <div className="font-semibold text-slate-900 text-[13px]">{p.name}</div>
                        <div className="text-[11px] text-slate-500 font-mono">
                          {p.owner_label.replace("Account ", "")} ({p.owner.slice(0, 6)}…
                          {p.owner.slice(-4)})
                        </div>
                      </td>
                      <td className="px-3 py-3.5">
                        <StatusBadge status={p.status} />
                      </td>
                      <td className="px-3 py-3.5 text-right">
                        <div className="font-mono text-xs font-medium text-slate-700 tabular-nums">
                          {p.quota.toLocaleString()}
                        </div>
                        {p.quota > 0 && (
                          <div className="mt-1 ml-auto w-16 h-1.5 rounded-full bg-slate-100 overflow-hidden">
                            <div
                              className="h-full rounded-full bg-emerald-500"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-3.5 text-right font-mono text-xs tabular-nums text-slate-700">
                        {p.issued.toLocaleString()}
                      </td>
                      <td className="px-3 py-3.5 text-right font-mono text-xs tabular-nums text-amber-700">
                        {p.retired.toLocaleString()}
                      </td>
                      <td className="px-3 py-3.5 text-right font-mono text-xs tabular-nums font-bold text-emerald-700">
                        {p.remaining.toLocaleString()}
                      </td>
                      <td className="px-3 py-3.5">
                        <span className="inline-block rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                          {p.source_digest.slice(0, 10)}…
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <button
                          onClick={() => setSelected(p)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-2xs"
                        >
                          <Eye className="h-3.5 w-3.5 text-slate-500" />
                          Inspect
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Register Modal */}
      {showRegister && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl border border-slate-200">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-slate-900">
                Register New Carbon Project
              </h3>
              <button
                onClick={() => setShowRegister(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Signer Account (Project Owner)
                </label>
                <select
                  value={regActor}
                  onChange={(e) => setRegActor(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                >
                  {accounts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.label} ({a.role})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Project ID (uint256)
                  </label>
                  <input
                    type="number"
                    min={1}
                    required
                    value={regId}
                    onChange={(e) => setRegId(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Display Name
                  </label>
                  <input
                    type="text"
                    required
                    value={regName}
                    onChange={(e) => setRegName(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Source Metadata String (hashed to bytes32 digest)
                </label>
                <input
                  type="text"
                  required
                  value={regSource}
                  onChange={(e) => setRegSource(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-mono"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRegister(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {busy ? "Submitting…" : "Submit registerProject"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Project Detail Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-2xl rounded-2xl bg-white p-6 shadow-xl border border-slate-200 max-h-[90vh] overflow-y-auto space-y-5">
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold text-emerald-700">
                    #{selected.project_id}
                  </span>
                  <StatusBadge status={selected.status} />
                </div>
                <h3 className="mt-1 text-xl font-bold text-slate-900">{selected.name}</h3>
                <p className="text-xs text-slate-500 font-mono mt-0.5">
                  Owner: {selected.owner}
                </p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-100">
                <div className="text-[11px] font-medium text-slate-500">Quota</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">
                  {selected.quota.toLocaleString()}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-100">
                <div className="text-[11px] font-medium text-slate-500">Issued</div>
                <div className="text-lg font-bold text-slate-900 tabular-nums">
                  {selected.issued.toLocaleString()}
                </div>
              </div>
              <div className="rounded-xl bg-amber-50/70 p-3.5 border border-amber-100">
                <div className="text-[11px] font-medium text-amber-800">Retired</div>
                <div className="text-lg font-bold text-amber-700 tabular-nums">
                  {selected.retired.toLocaleString()}
                </div>
              </div>
              <div className="rounded-xl bg-emerald-50 p-3.5 border border-emerald-100">
                <div className="text-[11px] font-medium text-emerald-800">Remaining</div>
                <div className="text-lg font-bold text-emerald-800 tabular-nums">
                  {selected.remaining.toLocaleString()}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 text-xs">
              <div className="font-semibold text-slate-500 mb-1">Source Digest (bytes32)</div>
              <div className="font-mono text-slate-800 break-all">{selected.source_digest}</div>
            </div>

            <div>
              <h4 className="text-sm font-bold text-slate-900 mb-2">
                Token Batches &amp; Holder Balances
              </h4>
              {selected.tokens.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-400">
                  No credits issued for this project yet.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {selected.tokens.map((t) => (
                    <div
                      key={t.token_id}
                      className="rounded-xl border border-slate-200 p-3.5 text-xs space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-slate-800">
                          Token ID: {t.token_id}
                        </span>
                        <span className="font-mono text-emerald-700 font-semibold tabular-nums">
                          Circulating Supply: {t.token_supply.toLocaleString()}
                        </span>
                      </div>
                      <div className="divide-y divide-slate-100">
                        {t.holders.map((h) => (
                          <div key={h.address} className="flex justify-between py-1.5">
                            <span className="text-slate-600">{h.label}</span>
                            <span className="font-mono font-semibold text-slate-900 tabular-nums">
                              {h.balance.toLocaleString()}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {selected.status === "Pending" && (
              <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-amber-900">
                  <CheckCircle2 className="h-4 w-4 text-amber-700" />
                  Approve Pending Project (Verifier Action)
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-amber-900 mb-1">
                      Signer Account
                    </label>
                    <select
                      value={approveActor}
                      onChange={(e) => setApproveActor(e.target.value)}
                      className="w-full rounded-xl border border-amber-300 bg-white px-2.5 py-2 text-xs"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-amber-900 mb-1">
                      Approved Quota (tCO2e)
                    </label>
                    <input
                      type="number"
                      min={1}
                      value={approveQuota}
                      onChange={(e) => setApproveQuota(e.target.value)}
                      className="w-full rounded-xl border border-amber-300 bg-white px-2.5 py-2 text-xs font-mono"
                    />
                  </div>
                </div>
                <button
                  onClick={() => handleApprove(selected.project_id)}
                  disabled={busy}
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {busy ? "Executing…" : `Approve Project #${selected.project_id}`}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
