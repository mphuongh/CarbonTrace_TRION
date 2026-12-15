import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { BarChart3, CheckCircle2, Layers, Scale } from "lucide-react";
import { api } from "../api";
import type { BenchmarkResponse } from "../types";
import { DataOriginBadge, StatusBadge } from "../components/Badge";

export function AnalyticsPage() {
  const [data, setData] = useState<BenchmarkResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [logScale, setLogScale] = useState(true);

  useEffect(() => {
    api
      .getBenchmarks()
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading && !data) {
    return <div className="p-8 text-sm text-slate-500">Loading archived benchmark results…</div>;
  }

  if (!data) return null;

  // Build grouped chart data for N=1, N=100, N=10,000
  const sizes = [1, 100, 10000];
  const chartData = sizes.map((n) => {
    const find = (d: string) =>
      data.week5_lifecycle_totals.find((r) => r.design === d && r.credits === n);
    return {
      workload: `N=${n.toLocaleString()}`,
      ERC1155: find("ERC1155")?.lifecycle_gas ?? 0,
      ERC20_RANGE: find("ERC20_RANGE")?.lifecycle_gas ?? 0,
      ERC721: find("ERC721")?.lifecycle_gas ?? 0,
    };
  });

  const n10000 = {
    erc1155: data.week5_lifecycle_totals.find(
      (r) => r.design === "ERC1155" && r.credits === 10000
    ),
    erc721: data.week5_lifecycle_totals.find(
      (r) => r.design === "ERC721" && r.credits === 10000
    ),
    erc20: data.week5_lifecycle_totals.find(
      (r) => r.design === "ERC20_RANGE" && r.credits === 10000
    ),
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Research &amp; Gas Analytics
          </h1>
          <p className="text-sm text-slate-500">
            Cross-design evaluation: ERC-1155-style vs. ERC-721-style vs. ERC-20
            serial-range across N=1, N=100, and N=10,000 credit lifecycles.
          </p>
        </div>
        <DataOriginBadge origin="archived" />
      </div>

      {/* Key N=10,000 Highlights */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-emerald-800">
            <span>ERC-1155-Style (N=10,000)</span>
            <span className="rounded bg-emerald-100 px-2 py-0.5 text-[11px]">3 tx</span>
          </div>
          <div className="mt-2 text-2xl font-bold font-mono text-slate-900">
            {n10000.erc1155?.lifecycle_gas.toLocaleString()}{" "}
            <span className="text-sm font-normal text-slate-500">gas</span>
          </div>
          <div className="mt-1 text-xs text-emerald-800">
            {n10000.erc1155?.gas_per_credit} gas/credit ·{" "}
            <strong>99.985% savings</strong> vs. ERC-721
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
            <span>ERC-20 Serial-Range (N=10,000)</span>
            <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px]">3 tx</span>
          </div>
          <div className="mt-2 text-2xl font-bold font-mono text-slate-900">
            {n10000.erc20?.lifecycle_gas.toLocaleString()}{" "}
            <span className="text-sm font-normal text-slate-500">gas</span>
          </div>
          <div className="mt-1 text-xs text-slate-500">
            {n10000.erc20?.gas_per_credit} gas/credit · 34.9% higher than ERC-1155
          </div>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-amber-900">
            <span>ERC-721-Style (N=10,000)</span>
            <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px]">30,000 tx</span>
          </div>
          <div className="mt-2 text-2xl font-bold font-mono text-slate-900">
            {n10000.erc721?.lifecycle_gas.toLocaleString()}{" "}
            <span className="text-sm font-normal text-slate-500">gas</span>
          </div>
          <div className="mt-1 text-xs text-amber-900">
            {n10000.erc721?.gas_per_credit.toLocaleString()} gas/credit · Measured across{" "}
            <strong>300 local blocks</strong>
          </div>
        </div>
      </div>

      {/* Logarithmic Lifecycle Gas Chart */}
      <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-emerald-600" />
              <h2 className="text-base font-semibold text-slate-900">
                Lifecycle Gas Comparison (Issue + Transfer + Retire)
              </h2>
            </div>
            <p className="text-xs text-slate-500">
              ERC-721 scales linearly (30,000 tx at N=10,000), while ERC-1155 and
              ERC-20-range remain O(1) (3 tx each).
            </p>
          </div>
          <button
            onClick={() => setLogScale((v) => !v)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            Y-Axis: {logScale ? "Logarithmic (Log10)" : "Linear"}
          </button>
        </div>

        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 20, left: 20, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="workload" tick={{ fontSize: 12, fill: "#475569" }} />
              <YAxis
                scale={logScale ? "log" : "linear"}
                domain={logScale ? [100000, 3000000000] : [0, "auto"]}
                allowDataOverflow
                tickFormatter={(v) =>
                  v >= 1_000_000_000
                    ? `${(v / 1_000_000_000).toFixed(1)}B`
                    : v >= 1_000_000
                    ? `${(v / 1_000_000).toFixed(1)}M`
                    : `${(v / 1_000).toFixed(0)}k`
                }
                tick={{ fontSize: 11, fill: "#475569" }}
              />
              <Tooltip
                formatter={(val: number) => `${val.toLocaleString()} gas`}
                contentStyle={{
                  borderRadius: "0.75rem",
                  borderColor: "#e2e8f0",
                  fontSize: "12px",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="ERC1155" name="ERC-1155-style" fill="#059669" radius={[4, 4, 0, 0]} />
              <Bar
                dataKey="ERC20_RANGE"
                name="ERC-20 Serial-Range"
                fill="#0ea5e9"
                radius={[4, 4, 0, 0]}
              />
              <Bar dataKey="ERC721" name="ERC-721-style" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Full Measured Table (Week 5 Completion Archive) */}
      <div className="rounded-xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200/80 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-emerald-600" />
            <h2 className="text-sm font-semibold text-slate-900">
              Measured Lifecycle Gas &amp; Transaction Counts (T5_lifecycle_totals.csv)
            </h2>
          </div>
          <span className="text-xs text-slate-500">
            Historical N=10,000 ERC-721 T5 projection: 2,019,746,000 gas vs. Week 5 measured:
            2,012,966,000 gas (-0.34%)
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Design</th>
                <th className="px-4 py-3 text-right">Credits (N)</th>
                <th className="px-4 py-3 text-right">Tx Count</th>
                <th className="px-4 py-3 text-right">Issue Gas</th>
                <th className="px-4 py-3 text-right">Transfer Gas</th>
                <th className="px-4 py-3 text-right">Retire Gas</th>
                <th className="px-4 py-3 text-right">Total Lifecycle Gas</th>
                <th className="px-4 py-3 text-right">Gas / Credit</th>
                <th className="px-4 py-3">Evidence Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.week5_lifecycle_totals.map((r, i) => (
                <tr key={i} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold text-slate-900">
                    {r.design}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.credits.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.transactions.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.issue_gas.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.transfer_gas.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">
                    {r.retire_gas.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs font-bold text-slate-900">
                    {r.lifecycle_gas.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs text-emerald-700">
                    {r.gas_per_credit.toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                      <CheckCircle2 className="h-3 w-3" />
                      {r.evidence_type === "measured_300_blocks"
                        ? "Measured (300 blocks)"
                        : "Measured"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Provenance Trade-Offs + Research Findings */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <Scale className="h-4 w-4 text-emerald-600" />
            <h2 className="text-sm font-semibold text-slate-900">
              Provenance Granularity Trade-Offs (T4)
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-3 py-2">Design</th>
                  <th className="px-3 py-2">Project Linkage</th>
                  <th className="px-3 py-2">Holder Tracking</th>
                  <th className="px-3 py-2">Individual Credit ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.traceability_capabilities.map((t) => (
                  <tr key={t.design}>
                    <td className="px-3 py-2.5 font-mono font-semibold text-slate-900">
                      {t.design}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-slate-600">{t.project_linkage}</td>
                    <td className="px-3 py-2.5 font-mono text-slate-600">{t.holder_tracking}</td>
                    <td className="px-3 py-2.5">
                      <span
                        className={`rounded px-1.5 py-0.5 font-medium ${
                          t.individual_credit_identity === "yes"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {t.individual_credit_identity}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Summary of Recorded Research Findings (T7)
          </h2>
          <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
            {data.research_findings.map((f) => (
              <div key={f.finding_id} className="rounded-lg bg-slate-50 p-3 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-slate-800">{f.finding_id}</span>
                  <StatusBadge status={f.classification} />
                </div>
                <div className="font-medium text-slate-900">{f.research_question}</div>
                <div className="text-slate-600">{f.observed_result}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
