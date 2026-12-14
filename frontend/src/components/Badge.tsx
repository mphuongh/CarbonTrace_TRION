export function DataOriginBadge({
  origin,
}: {
  origin: "live" | "indexed" | "archived";
}) {
  if (origin === "live") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-600/20">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
        Live On-Chain State (Anvil)
      </span>
    );
  }
  if (origin === "indexed") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-medium text-sky-700 ring-1 ring-sky-600/20">
        <span className="h-1.5 w-1.5 rounded-full bg-sky-500" />
        Indexed On-Chain Events
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-600/20">
      <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
      Archived Research Evidence (Read-Only)
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    Approved: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    Pending: "bg-amber-50 text-amber-700 ring-amber-600/20",
    pass: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    Supported: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    supported: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    inconclusive: "bg-slate-100 text-slate-700 ring-slate-500/20",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${
        styles[status] || "bg-slate-100 text-slate-700 ring-slate-500/20"
      }`}
    >
      {status}
    </span>
  );
}

export function EventBadge({ name }: { name: string }) {
  const colors: Record<string, string> = {
    ProjectRegistered: "bg-slate-100 text-slate-700",
    ProjectApproved: "bg-emerald-50 text-emerald-700",
    CreditsIssued: "bg-teal-50 text-teal-700",
    TransferSingle: "bg-sky-50 text-sky-700",
    TransferBatch: "bg-indigo-50 text-indigo-700",
    CreditsRetired: "bg-amber-50 text-amber-800",
    RoleUpdated: "bg-purple-50 text-purple-700",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-semibold ${
        colors[name] || "bg-slate-100 text-slate-700"
      }`}
    >
      {name}
    </span>
  );
}
