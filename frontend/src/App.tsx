import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Check,
  Copy,
  Database,
  FolderKanban,
  GitCommitHorizontal,
  LayoutDashboard,
  Leaf,
  RotateCcw,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { api } from "./api";
import type { ContractInfo, DashboardResponse } from "./types";
import { OverviewPage } from "./pages/OverviewPage";
import { RegistryPage } from "./pages/RegistryPage";
import { LifecyclePage } from "./pages/LifecyclePage";
import { ExplorerPage } from "./pages/ExplorerPage";
import { BerkeleyPage } from "./pages/BerkeleyPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";

declare global {
  interface Window {
    ethereum?: {
      request: (args: { method: string; params?: unknown[] }) => Promise<unknown>;
    };
  }
}

type TabId = "overview" | "registry" | "lifecycle" | "explorer" | "berkeley" | "analytics";

const NAV_ITEMS: { id: TabId; label: string; icon: React.ElementType; section: string }[] = [
  { id: "overview", label: "Overview Dashboard", icon: LayoutDashboard, section: "Live Registry" },
  { id: "registry", label: "Project Registry", icon: FolderKanban, section: "Live Registry" },
  { id: "lifecycle", label: "Credit Lifecycle", icon: GitCommitHorizontal, section: "Live Registry" },
  { id: "explorer", label: "Tx & Audit Explorer", icon: Activity, section: "Live Registry" },
  { id: "berkeley", label: "Berkeley Reconciliation", icon: Database, section: "Research Evidence" },
  { id: "analytics", label: "Gas & Research Analytics", icon: BarChart3, section: "Research Evidence" },
];

export function App() {
  const [tab, setTab] = useState<TabId>("overview");
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [contractInfo, setContractInfo] = useState<ContractInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [metamaskAccount, setMetamaskAccount] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [copiedAddr, setCopiedAddr] = useState(false);

  const refreshAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dash, contract] = await Promise.all([api.getDashboard(), api.getContract()]);
      setDashboard(dash);
      setContractInfo(contract);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect to backend API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function connectMetaMask() {
    if (!window.ethereum) {
      alert("MetaMask is not detected in this browser. You can use Local Demo Accounts directly.");
      return;
    }
    try {
      const accounts = (await window.ethereum.request({
        method: "eth_requestAccounts",
      })) as string[];
      const chainIdHex = (await window.ethereum.request({
        method: "eth_chainId",
      })) as string;
      const chainId = parseInt(chainIdHex, 16);
      if (chainId !== 31337) {
        alert(
          `Connected wallet is on Chain ID ${chainId}. Please switch MetaMask to Local Anvil (Chain ID 31337, RPC http://127.0.0.1:8545).`
        );
      }
      if (accounts[0]) {
        setMetamaskAccount(accounts[0]);
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function handleResetDemo() {
    setResetting(true);
    try {
      await api.resetDemo();
      await refreshAll();
      setConfirmReset(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setResetting(false);
    }
  }

  function copyContractAddress(addr: string) {
    void navigator.clipboard.writeText(addr);
    setCopiedAddr(true);
    setTimeout(() => setCopiedAddr(false), 1800);
  }

  const chain = dashboard?.chain_status;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-slate-50/80 text-slate-900">
      {/* Sidebar */}
      <aside className="w-full lg:w-68 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-200/90 bg-white flex flex-col">
        <div className="flex items-center justify-between px-5 py-4.5 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-600 to-teal-700 text-white shadow-sm shadow-emerald-600/20">
              <Leaf className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900 flex items-center gap-1.5">
                CarbonTrace
                <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 ring-1 ring-emerald-600/20">
                  TRION
                </span>
              </div>
              <div className="text-[11px] font-medium text-slate-500">
                IS355 Carbon Registry
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-6 overflow-x-auto lg:overflow-visible">
          {["Live Registry", "Research Evidence"].map((section) => (
            <div key={section}>
              <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">
                {section}
              </div>
              <div className="flex lg:flex-col gap-1">
                {NAV_ITEMS.filter((i) => i.section === section).map((item) => {
                  const Icon = item.icon;
                  const active = tab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setTab(item.id)}
                      className={`group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] font-medium whitespace-nowrap transition-all ${
                        active
                          ? "bg-emerald-50/90 text-emerald-900 font-semibold shadow-2xs ring-1 ring-emerald-600/15"
                          : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                      }`}
                    >
                      {active && (
                        <span className="hidden lg:block absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-emerald-600" />
                      )}
                      <Icon
                        className={`h-4 w-4 shrink-0 transition-colors ${
                          active
                            ? "text-emerald-600"
                            : "text-slate-400 group-hover:text-slate-600"
                        }`}
                      />
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="hidden lg:block p-4 m-3 rounded-xl bg-slate-50 border border-slate-200/70 text-[11px] text-slate-500 space-y-1.5">
          <div className="flex items-center gap-1.5 font-semibold text-slate-700">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            Research Prototype
          </div>
          <p className="leading-relaxed">
            Runs on local Anvil EVM (`Vyper 0.4.3`). Tokens are simulated for academic
            evaluation and are not legally certified offsets.
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/90 bg-white/85 px-6 py-3 backdrop-blur-md">
          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <span
              className={`inline-flex items-center gap-2 rounded-full px-3 py-1 font-medium ring-1 ${
                chain?.connected
                  ? "bg-emerald-50/80 text-emerald-800 ring-emerald-600/20"
                  : "bg-rose-50 text-rose-700 ring-rose-600/20"
              }`}
            >
              <span className="relative flex h-2 w-2">
                {chain?.connected && (
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                )}
                <span
                  className={`relative inline-flex rounded-full h-2 w-2 ${
                    chain?.connected ? "bg-emerald-500" : "bg-rose-500"
                  }`}
                />
              </span>
              {chain?.connected
                ? `Anvil Local EVM · Chain ${chain.chain_id} · Block #${chain.block_number}`
                : "Anvil Disconnected"}
            </span>

            {chain?.contract_address && (
              <button
                onClick={() => copyContractAddress(chain.contract_address!)}
                title="Copy deployed CarbonTrace.vy address"
                className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-slate-100/90 hover:bg-slate-200/70 px-3 py-1 font-mono text-[11px] text-slate-700 transition-colors"
              >
                <span className="text-slate-400">Contract:</span>
                <span>
                  {chain.contract_address.slice(0, 8)}…{chain.contract_address.slice(-6)}
                </span>
                {copiedAddr ? (
                  <Check className="h-3 w-3 text-emerald-600" />
                ) : (
                  <Copy className="h-3 w-3 text-slate-400" />
                )}
              </button>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={connectMetaMask}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-all ${
                metamaskAccount
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 shadow-2xs"
              }`}
            >
              <Wallet className="h-3.5 w-3.5 text-slate-500" />
              {metamaskAccount
                ? `${metamaskAccount.slice(0, 6)}…${metamaskAccount.slice(-4)}`
                : "Connect MetaMask"}
            </button>
            <button
              onClick={() => setConfirmReset(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:border-slate-300 shadow-2xs transition-all"
            >
              <RotateCcw className="h-3.5 w-3.5 text-slate-500" />
              Reset Demo
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {error && (
            <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 shadow-xs">
              <strong>Connection Error:</strong> {error}. Make sure Anvil and FastAPI are running.
            </div>
          )}

          {tab === "overview" && (
            <OverviewPage
              data={dashboard}
              loading={loading}
              onNavigate={(t) => setTab(t as TabId)}
            />
          )}
          {tab === "registry" && (
            <RegistryPage
              projects={dashboard?.projects ?? []}
              accounts={contractInfo?.demo_accounts ?? []}
              onRefresh={refreshAll}
            />
          )}
          {tab === "lifecycle" && (
            <LifecyclePage
              projects={dashboard?.projects ?? []}
              accounts={contractInfo?.demo_accounts ?? []}
              contractInfo={contractInfo}
              metamaskAccount={metamaskAccount}
              onRefresh={refreshAll}
            />
          )}
          {tab === "explorer" && <ExplorerPage />}
          {tab === "berkeley" && <BerkeleyPage />}
          {tab === "analytics" && <AnalyticsPage />}
        </main>
      </div>

      {/* Confirm Reset Modal */}
      {confirmReset && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl border border-slate-200 space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <RotateCcw className="h-4 w-4" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                Reset Local Demo State?
              </h3>
            </div>
            <p className="text-xs leading-relaxed text-slate-600">
              This resets the local Anvil EVM, deploys a fresh{" "}
              <code className="font-mono bg-slate-100 px-1 py-0.5 rounded">CarbonTrace.vy</code>{" "}
              contract, assigns Verifier &amp; Issuer roles, and seeds Projects #101, #102, and #103.
            </p>
            <div className="flex justify-end gap-2 pt-1">
              <button
                onClick={() => setConfirmReset(false)}
                className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                onClick={handleResetDemo}
                disabled={resetting}
                className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50 shadow-xs"
              >
                {resetting ? "Resetting…" : "Confirm Reset"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
export default App;
