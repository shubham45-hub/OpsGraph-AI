const colors = {
  P1: "bg-red-500/15 text-red-500",
  P2: "bg-orange-500/15 text-orange-500",
  P3: "bg-blue-500/15 text-blue-500",
  P4: "bg-slate-500/15 text-slate-500",

  RUNNING: "bg-blue-500/15 text-blue-500",
  QUEUED: "bg-slate-500/15 text-slate-500",
  SUCCEEDED: "bg-green-500/15 text-green-500",
  FAILED: "bg-red-500/15 text-red-500",
  INTERRUPTED: "bg-orange-500/15 text-orange-500",

  OPEN: "bg-orange-500/15 text-orange-500",
  RESOLVED: "bg-green-500/15 text-green-500",
  CLOSED: "bg-slate-500/15 text-slate-500"
};

export default function StatusBadge({ value }) {
  return (
    <span
      className={`rounded-full px-3 py-1
        text-xs font-semibold
        ${colors[value] ||
          "bg-slate-500/15 text-slate-500"}`}
    >
      {value || "UNKNOWN"}
    </span>
  );
}