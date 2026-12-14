import React, { useState } from "react";
import {
  ArrowRightLeft,
  CheckCircle2,
  Coins,
  FilePlus2,
  Flame,
  Lock,
  ShieldAlert,
  Wallet,
} from "lucide-react";
import { createWalletClient, custom, keccak256, publicActions, stringToHex } from "viem";
import { api } from "../api";
import type { ContractInfo, DemoAccount, ProjectRecord, TxResult } from "../types";
import { DataOriginBadge } from "../components/Badge";
import { TxReceiptBanner } from "../components/TxReceiptBanner";

type StepId = "register" | "approve" | "issue" | "transfer" | "retire";

const STEPS: { id: StepId; num: number; label: string; icon: React.ElementType; desc: string }[] = [
  { id: "register", num: 1, label: "Register", icon: FilePlus2, desc: "Pending project" },
  { id: "approve", num: 2, label: "Approve", icon: CheckCircle2, desc: "Set quota" },
  { id: "issue", num: 3, label: "Issue", icon: Coins, desc: "Mint credits" },
  { id: "transfer", num: 4, label: "Transfer", icon: ArrowRightLeft, desc: "Move balance" },
  { id: "retire", num: 5, label: "Retire", icon: Flame, desc: "Burn supply" },
];

export function LifecyclePage({
  projects,
  accounts,
  contractInfo,
  metamaskAccount,
  onRefresh,
}: {
  projects: ProjectRecord[];
  accounts: DemoAccount[];
  contractInfo: ContractInfo | null;
  metamaskAccount: string | null;
  onRefresh: () => Promise<void>;
}) {
  const [step, setStep] = useState<StepId>("approve");
  const [signingMode, setSigningMode] = useState<"demo" | "metamask">("demo");
  const [busy, setBusy] = useState(false);
  const [txResult, setTxResult] = useState<TxResult | null>(null);

  // Step 1: Register
  const [regActor, setRegActor] = useState("owner_a");
  const [regId, setRegId] = useState("104");
  const [regName, setRegName] = useState("Highland Bamboo Carbon");
  const [regSource, setRegSource] = useState("demo|VCS|104|Highland-Bamboo");

  // Step 2: Approve
  const [appActor, setAppActor] = useState("verifier");
  const [appProjectId, setAppProjectId] = useState("103");
  const [appQuota, setAppQuota] = useState("15000");

  // Step 3: Issue
  const [issActor, setIssActor] = useState("issuer");
  const [issProjectId, setIssProjectId] = useState("101");
  const [issTokenId, setIssTokenId] = useState("10101");
  const [issAmount, setIssAmount] = useState("1000");
  const [issReplay, setIssReplay] = useState(`issue-${Date.now()}`);

  // Step 4: Transfer
  const [trActor, setTrActor] = useState("owner_a");
  const [trFrom, setTrFrom] = useState(accounts[3]?.address || "");
  const [trTo, setTrTo] = useState(accounts[5]?.address || "");
  const [trTokenId, setTrTokenId] = useState("10101");
  const [trAmount, setTrAmount] = useState("500");

  // Step 5: Retire
  const [retActor, setRetActor] = useState("buyer");
  const [retTokenId, setRetTokenId] = useState("10101");
  const [retAmount, setRetAmount] = useState("250");
  const [retReplay, setRetReplay] = useState(`retire-${Date.now()}`);

  async function executeWithMetamask(
    functionName: string,
    args: unknown[]
  ): Promise<TxResult> {
    if (!window.ethereum || !metamaskAccount || !contractInfo) {
      throw new Error("MetaMask is not connected.");
    }
    const client = createWalletClient({
      account: metamaskAccount as `0x${string}`,
      transport: custom(window.ethereum),
    }).extend(publicActions);

    const hash = await client.writeContract({
      address: contractInfo.contract_address as `0x${string}`,
      abi: contractInfo.abi,
      functionName,
      args,
      chain: undefined,
    });
    const receipt = await client.waitForTransactionReceipt({ hash });
    return {
      success: receipt.status === "success",
      tx_hash: hash,
      block_number: Number(receipt.blockNumber),
      gas_used: Number(receipt.gasUsed),
      actor_id: "metamask",
      actor_address: metamaskAccount,
      actor_label: `MetaMask (${metamaskAccount.slice(0, 8)}…)`,
      events: [],
      error: receipt.status === "success" ? null : "Transaction reverted",
    };
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      let res: TxResult;
      if (signingMode === "metamask" && metamaskAccount) {
        if (step === "register") {
          res = await executeWithMetamask("registerProject", [
            BigInt(regId),
            keccak256(stringToHex(regSource)),
          ]);
        } else if (step === "approve") {
          res = await executeWithMetamask("approveProject", [
            BigInt(appProjectId),
            BigInt(appQuota),
          ]);
        } else if (step === "issue") {
          res = await executeWithMetamask("issueCredits", [
            BigInt(issProjectId),
            BigInt(issTokenId),
            BigInt(issAmount),
            keccak256(stringToHex(issReplay)),
          ]);
        } else if (step === "transfer") {
          res = await executeWithMetamask("safeTransferFrom", [
            trFrom as `0x${string}`,
            trTo as `0x${string}`,
            BigInt(trTokenId),
            BigInt(trAmount),
            "0x",
          ]);
        } else {
          res = await executeWithMetamask("retireCredits", [
            BigInt(retTokenId),
            BigInt(retAmount),
            keccak256(stringToHex(retReplay)),
          ]);
        }
      } else {
        if (step === "register") {
          res = await api.registerProject({
            actor_id: regActor,
            project_id: Number(regId),
            source_label: regSource,
            name: regName,
          });
        } else if (step === "approve") {
          res = await api.approveProject({
            actor_id: appActor,
            project_id: Number(appProjectId),
            quota: Number(appQuota),
          });
        } else if (step === "issue") {
          res = await api.issueCredits({
            actor_id: issActor,
            project_id: Number(issProjectId),
            token_id: Number(issTokenId),
            amount: Number(issAmount),
            replay_label: issReplay,
          });
          setIssReplay(`issue-${Date.now()}`);
        } else if (step === "transfer") {
          res = await api.transferCredits({
            actor_id: trActor,
            from_address: trFrom,
            to_address: trTo,
            token_id: Number(trTokenId),
            amount: Number(trAmount),
          });
        } else {
          res = await api.retireCredits({
            actor_id: retActor,
            token_id: Number(retTokenId),
            amount: Number(retAmount),
            replay_label: retReplay,
          });
          setRetReplay(`retire-${Date.now()}`);
        }
      }
      setTxResult(res);
      await onRefresh();
    } catch (err) {
      setTxResult({
        success: false,
        tx_hash: "0x0",
        block_number: 0,
        gas_used: 0,
        actor_id: signingMode,
        actor_address: metamaskAccount || "",
        actor_label: signingMode,
        events: [],
        error: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setBusy(false);
    }
  }

  async function runRejectionDemo(kind: "unauth_issue" | "over_quota" | "replay") {
    setBusy(true);
    try {
      let res: TxResult;
      if (kind === "unauth_issue") {
        res = await api.issueCredits({
          actor_id: "outsider",
          project_id: 101,
          token_id: 10101,
          amount: 100,
          replay_label: `unauth-${Date.now()}`,
        });
      } else if (kind === "over_quota") {
        res = await api.issueCredits({
          actor_id: "issuer",
          project_id: 102,
          token_id: 10201,
          amount: 999999,
          replay_label: `overquota-${Date.now()}`,
        });
      } else {
        res = await api.issueCredits({
          actor_id: "issuer",
          project_id: 101,
          token_id: 10101,
          amount: 10,
          replay_label: "seed-issue-101-1",
        });
      }
      setTxResult(res);
      await onRefresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Credit Lifecycle Workbench
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Execute real state-changing transactions against{" "}
            <code className="font-mono text-xs bg-slate-100 px-1.5 py-0.5 rounded">
              CarbonTrace.vy
            </code>{" "}
            and inspect emitted events, gas usage, and EVM revert guards.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DataOriginBadge origin="live" />
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 text-xs shadow-2xs">
            <button
              onClick={() => setSigningMode("demo")}
              className={`rounded-lg px-3 py-1.5 font-semibold transition-colors ${
                signingMode === "demo"
                  ? "bg-emerald-600 text-white"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Local Demo Accounts
            </button>
            <button
              onClick={() => setSigningMode("metamask")}
              disabled={!metamaskAccount}
              title={metamaskAccount ? "Sign via MetaMask" : "Connect MetaMask in top bar first"}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-semibold transition-colors ${
                signingMode === "metamask"
                  ? "bg-emerald-600 text-white"
                  : "text-slate-600 hover:bg-slate-50 disabled:opacity-40"
              }`}
            >
              <Wallet className="h-3.5 w-3.5" />
              MetaMask
            </button>
          </div>
        </div>
      </div>

      {/* Stepper */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {STEPS.map((s) => {
          const Icon = s.icon;
          const active = step === s.id;
          return (
            <button
              key={s.id}
              onClick={() => setStep(s.id)}
              className={`flex items-center gap-3 rounded-2xl border p-3.5 text-left transition-all ${
                active
                  ? "border-emerald-500 bg-emerald-50/80 shadow-xs ring-1 ring-emerald-500/25"
                  : "border-slate-200/90 bg-white hover:border-slate-300 shadow-2xs"
              }`}
            >
              <div
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-xs font-bold transition-colors ${
                  active
                    ? "bg-emerald-600 text-white shadow-xs"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                <Icon className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold text-slate-900">
                  {s.num}. {s.label}
                </div>
                <div className="text-[11px] text-slate-500">{s.desc}</div>
              </div>
            </button>
          );
        })}
      </div>

      <TxReceiptBanner result={txResult} onDismiss={() => setTxResult(null)} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Transaction Form */}
        <div className="lg:col-span-2 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs">
          <form onSubmit={handleSubmit} className="space-y-5">
            {step === "register" && (
              <>
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-base font-bold text-slate-900">
                    Step 1: Register Project (<code>registerProject</code>)
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Creates a new project record in Pending status with an immutable source digest.
                  </p>
                </div>
                {signingMode === "demo" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Demo Signer Account
                    </label>
                    <select
                      value={regActor}
                      onChange={(e) => setRegActor(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label} ({a.role})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Project ID
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={regId}
                      onChange={(e) => setRegId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Project Display Name
                    </label>
                    <input
                      type="text"
                      required
                      value={regName}
                      onChange={(e) => setRegName(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Source Metadata (hashed to <code>bytes32</code> digest)
                  </label>
                  <input
                    type="text"
                    required
                    value={regSource}
                    onChange={(e) => setRegSource(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                  />
                </div>
              </>
            )}

            {step === "approve" && (
              <>
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-base font-bold text-slate-900">
                    Step 2: Approve Project &amp; Set Quota (<code>approveProject</code>)
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Only an authorized Verifier can approve a Pending project and assign its cap.
                  </p>
                </div>
                {signingMode === "demo" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Demo Signer Account (Requires Verifier Role)
                    </label>
                    <select
                      value={appActor}
                      onChange={(e) => setAppActor(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label} ({a.role})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Project ID
                    </label>
                    <select
                      value={appProjectId}
                      onChange={(e) => setAppProjectId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {projects.map((p) => (
                        <option key={p.project_id} value={p.project_id}>
                          #{p.project_id} {p.name} ({p.status})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Approved Quota (tCO2e)
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={appQuota}
                      onChange={(e) => setAppQuota(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                </div>
              </>
            )}

            {step === "issue" && (
              <>
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-base font-bold text-slate-900">
                    Step 3: Issue Credits (<code>issueCredits</code>)
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Mints ERC-1155 batch credits to the project owner within the approved quota.
                  </p>
                </div>
                {signingMode === "demo" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Demo Signer Account (Requires Issuer Role)
                    </label>
                    <select
                      value={issActor}
                      onChange={(e) => setIssActor(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label} ({a.role})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Approved Project
                    </label>
                    <select
                      value={issProjectId}
                      onChange={(e) => setIssProjectId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm bg-white"
                    >
                      {projects.map((p) => (
                        <option key={p.project_id} value={p.project_id}>
                          #{p.project_id} (Avail: {p.available_quota.toLocaleString()})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Batch Token ID
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={issTokenId}
                      onChange={(e) => setIssTokenId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Amount (tCO2e)
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={issAmount}
                      onChange={(e) => setIssAmount(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Replay Protection Key (hashed to <code>bytes32</code>)
                  </label>
                  <input
                    type="text"
                    required
                    value={issReplay}
                    onChange={(e) => setIssReplay(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                  />
                </div>
              </>
            )}

            {step === "transfer" && (
              <>
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-base font-bold text-slate-900">
                    Step 4: Transfer Credits (<code>safeTransferFrom</code>)
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Transfers carbon-credit batches between holders on-chain.
                  </p>
                </div>
                {signingMode === "demo" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Demo Signer Account (Must match Sender)
                    </label>
                    <select
                      value={trActor}
                      onChange={(e) => {
                        setTrActor(e.target.value);
                        const found = accounts.find((a) => a.id === e.target.value);
                        if (found) setTrFrom(found.address);
                      }}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      From Address
                    </label>
                    <select
                      value={trFrom}
                      onChange={(e) => setTrFrom(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-xs font-mono bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.address}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      To Address
                    </label>
                    <select
                      value={trTo}
                      onChange={(e) => setTrTo(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-xs font-mono bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.address}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Token ID
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={trTokenId}
                      onChange={(e) => setTrTokenId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Amount
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={trAmount}
                      onChange={(e) => setTrAmount(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                </div>
              </>
            )}

            {step === "retire" && (
              <>
                <div className="border-b border-slate-100 pb-3">
                  <h2 className="text-base font-bold text-slate-900">
                    Step 5: Retire Credits (<code>retireCredits</code>)
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Permanently burns credits from the holder's balance and records retirement.
                  </p>
                </div>
                {signingMode === "demo" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Demo Signer Account (Credit Holder)
                    </label>
                    <select
                      value={retActor}
                      onChange={(e) => setRetActor(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm bg-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Token ID
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={retTokenId}
                      onChange={(e) => setRetTokenId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Amount to Retire
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={retAmount}
                      onChange={(e) => setRetAmount(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Replay Protection Key
                  </label>
                  <input
                    type="text"
                    required
                    value={retReplay}
                    onChange={(e) => setRetReplay(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-mono"
                  />
                </div>
              </>
            )}

            <div className="pt-2">
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50 transition-all"
              >
                {busy ? "Signing & Mining on Anvil…" : `Execute ${step.toUpperCase()} Transaction`}
              </button>
            </div>
          </form>
        </div>

        {/* Right Panel: Guardrail Demos + Live Balances */}
        <div className="space-y-5">
          <div className="rounded-2xl border border-rose-200/90 bg-gradient-to-b from-rose-50/80 to-white p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-rose-900">
              <ShieldAlert className="h-4 w-4 text-rose-600" />
              On-Chain Guardrail Demonstrations
            </div>
            <p className="text-xs text-rose-800/85 leading-relaxed">
              Trigger real EVM-reverted transactions to verify access control, quota caps,
              and replay protection.
            </p>
            <div className="space-y-2">
              <button
                onClick={() => runRejectionDemo("unauth_issue")}
                disabled={busy}
                className="w-full flex items-center gap-2 rounded-xl border border-rose-200 bg-white px-3 py-2.5 text-left text-xs font-semibold text-rose-800 hover:bg-rose-50/70 disabled:opacity-50 transition-colors"
              >
                <Lock className="h-3.5 w-3.5 shrink-0 text-rose-500" />
                <span>1. Test Unauthorized Issuance (Outsider #6 → "not issuer")</span>
              </button>
              <button
                onClick={() => runRejectionDemo("over_quota")}
                disabled={busy}
                className="w-full flex items-center gap-2 rounded-xl border border-rose-200 bg-white px-3 py-2.5 text-left text-xs font-semibold text-rose-800 hover:bg-rose-50/70 disabled:opacity-50 transition-colors"
              >
                <Lock className="h-3.5 w-3.5 shrink-0 text-rose-500" />
                <span>2. Test Over-Quota Issuance (999,999 on #102 → "over quota")</span>
              </button>
              <button
                onClick={() => runRejectionDemo("replay")}
                disabled={busy}
                className="w-full flex items-center gap-2 rounded-xl border border-rose-200 bg-white px-3 py-2.5 text-left text-xs font-semibold text-rose-800 hover:bg-rose-50/70 disabled:opacity-50 transition-colors"
              >
                <Lock className="h-3.5 w-3.5 shrink-0 text-rose-500" />
                <span>3. Test Replay Key Reuse ("seed-issue-101-1" → "replay")</span>
              </button>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs space-y-3">
            <h3 className="text-sm font-bold text-slate-900">
              Live On-Chain Token Balances
            </h3>
            <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
              {projects.map((p) => (
                <div
                  key={p.project_id}
                  className="rounded-xl bg-slate-50/90 border border-slate-100 p-3 text-xs space-y-2"
                >
                  <div className="flex justify-between font-bold text-slate-800">
                    <span>
                      #{p.project_id} {p.name.split(" ").slice(0, 2).join(" ")}
                    </span>
                    <span className="font-mono text-emerald-700 tabular-nums">
                      {p.remaining.toLocaleString()} left
                    </span>
                  </div>
                  {p.tokens.map((t) => (
                    <div key={t.token_id} className="pl-2.5 border-l-2 border-emerald-400 space-y-1">
                      <div className="font-mono text-[11px] text-slate-500 tabular-nums">
                        Token {t.token_id} · Supply {t.token_supply.toLocaleString()}
                      </div>
                      {t.holders.map((h) => (
                        <div key={h.address} className="flex justify-between text-[11px]">
                          <span className="text-slate-600 truncate max-w-[160px]">
                            {h.label}
                          </span>
                          <span className="font-mono font-bold text-slate-900 tabular-nums">
                            {h.balance.toLocaleString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
