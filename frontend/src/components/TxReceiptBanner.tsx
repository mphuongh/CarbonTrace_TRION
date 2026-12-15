import { AlertTriangle, CheckCircle2, Fuel, Hash, Layers } from "lucide-react";
import type { TxResult } from "../types";
import { EventBadge } from "./Badge";

export function TxReceiptBanner({
  result,
  onDismiss,
}: {
  result: TxResult | null;
  onDismiss: () => void;
}) {
  if (!result) return null;

  return (
    <div
      className={`rounded-xl border p-4 shadow-xs ${
        result.success
          ? "border-emerald-200 bg-emerald-50/70"
          : "border-rose-200 bg-rose-50/80"
      }`}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          {result.success ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          ) : (
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          )}
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`text-sm font-semibold ${
                  result.success ? "text-emerald-900" : "text-rose-900"
                }`}
              >
                {result.success
                  ? "Transaction Confirmed on Local Anvil EVM"
                  : "Transaction Reverted by Smart Contract"}
              </span>
              <span className="rounded bg-white/80 px-2 py-0.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200">
                Signer: {result.actor_label}
              </span>
            </div>

            {!result.success && result.error && (
              <p className="text-sm font-medium text-rose-800 break-words">
                Revert Reason:{" "}
                <code className="rounded bg-rose-100 px-1.5 py-0.5 break-all">
                  {result.error}
                </code>
              </p>
            )}

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1 font-mono break-all">
                <Hash className="h-3.5 w-3.5 text-slate-400" />
                Tx: {result.tx_hash}
              </span>
              <span className="inline-flex items-center gap-1">
                <Layers className="h-3.5 w-3.5 text-slate-400" />
                Block #{result.block_number}
              </span>
              <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                <Fuel className="h-3.5 w-3.5 text-slate-400" />
                {result.gas_used.toLocaleString()} gas
              </span>
            </div>

            {result.events.length > 0 && (
              <div className="pt-1">
                <div className="text-xs font-medium text-slate-500 mb-1">
                  Emitted Events ({result.events.length}):
                </div>
                <div className="flex flex-wrap gap-2">
                  {result.events.map((ev, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 rounded-lg bg-white px-2.5 py-1 text-xs ring-1 ring-slate-200"
                    >
                      <EventBadge name={ev.event} />
                      <span className="font-mono text-slate-600">
                        {Object.entries(ev.args)
                          .slice(0, 3)
                          .map(([k, v]) => `${k}=${String(v).slice(0, 14)}`)
                          .join(" · ")}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
        <button
          onClick={onDismiss}
          className="rounded-lg px-2 py-1 text-xs font-medium text-slate-500 hover:bg-white/60 hover:text-slate-700"
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}
