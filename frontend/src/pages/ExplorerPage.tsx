import { useEffect, useState } from "react";
import { Info, RefreshCw, Search } from "lucide-react";
import { api } from "../api";
import type { IndexedEvent } from "../types";
import { DataOriginBadge, EventBadge } from "../components/Badge";

const EVENT_TYPES = [
  "ALL",
  "ProjectRegistered",
  "ProjectApproved",
  "CreditsIssued",
  "TransferSingle",
  "TransferBatch",
  "CreditsRetired",
  "RoleUpdated",
];

export function ExplorerPage() {
  const [events, setEvents] = useState<IndexedEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [projectFilter, setProjectFilter] = useState("");
  const [txFilter, setTxFilter] = useState("");
  const [tokenFilter, setTokenFilter] = useState("");
  const [eventType, setEventType] = useState("ALL");

  async function loadEvents() {
    setLoading(true);
    try {
      const res = await api.getEvents({
        project_id: projectFilter ? Number(projectFilter) : undefined,
        tx_hash: txFilter.trim() || undefined,
        token_id: tokenFilter.trim() || undefined,
        event_type: eventType,
      });
      setEvents(res.events);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadEvents();
  }, [eventType]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Transaction &amp; Audit Explorer
          </h1>
          <p className="text-sm text-slate-500">
            Chronological log of decoded EVM events emitted by{" "}
            <code className="font-mono text-xs bg-slate-100 px-1.5 py-0.5 rounded">
              CarbonTrace.vy
            </code>
            .
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DataOriginBadge origin="indexed" />
          <button
            onClick={() => void loadEvents()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh Logs
          </button>
        </div>
      </div>

      {/* Event vs State distinction banner */}
      <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-4 flex items-start gap-3">
        <Info className="h-5 w-5 text-sky-600 shrink-0 mt-0.5" />
        <div className="text-xs text-sky-900 space-y-1">
          <div className="font-semibold">
            Event-Derived Audit Trail vs. Direct Contract-State Reads
          </div>
          <p>
            This table displays <strong>event logs</strong> indexed from Anvil blocks (historical
            provenance). Authoritative current balances and quotas on the Overview and Registry
            pages are read directly from contract storage via{" "}
            <code className="font-mono">readProject()</code> and{" "}
            <code className="font-mono">balanceOf()</code>.
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-xs grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">
            Event Type
          </label>
          <select
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
          >
            {EVENT_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">
            Project ID
          </label>
          <input
            type="number"
            value={projectFilter}
            onChange={(e) => setProjectFilter(e.target.value)}
            placeholder="e.g. 101"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">
            Token ID
          </label>
          <input
            type="text"
            value={tokenFilter}
            onChange={(e) => setTokenFilter(e.target.value)}
            placeholder="e.g. 10101"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">
            Tx Hash (partial)
          </label>
          <input
            type="text"
            value={txFilter}
            onChange={(e) => setTxFilter(e.target.value)}
            placeholder="0x..."
            className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono"
          />
        </div>
        <div className="flex items-end">
          <button
            onClick={() => void loadEvents()}
            className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
          >
            <Search className="h-3.5 w-3.5" />
            Apply Filters
          </button>
        </div>
      </div>

      {/* Events Table */}
      <div className="rounded-xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Block / Log</th>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Tx Hash</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Project / Token</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3 text-right">Gas Used</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    {loading ? "Indexing Anvil logs…" : "No matching events found."}
                  </td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={`${ev.tx_hash}-${ev.log_index}`} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      #{ev.block_number} <span className="text-slate-400">:{ev.log_index}</span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(ev.timestamp * 1000).toLocaleTimeString()}
                    </td>
                    <td className="px-4 py-3">
                      <EventBadge name={ev.event} />
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {ev.tx_hash.slice(0, 12)}…{ev.tx_hash.slice(-6)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {ev.actor_label}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {ev.project_id !== null ? `P#${ev.project_id}` : "—"}
                      {ev.token_id ? ` · T#${ev.token_id}` : ""}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-slate-800">
                      {ev.amount !== null ? ev.amount.toLocaleString() : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-slate-500">
                      {ev.gas_used.toLocaleString()}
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
