import { Check, Circle, Search, Layers, ScanLine, ShieldCheck, FileText } from "lucide-react";

const stages = [
  { label: "Detect & triage", icon: Search, nodes: ["triage"] },
  { label: "Gather evidence", icon: Layers, nodes: ["rag", "rca"] },
  { label: "Analyze cause", icon: ScanLine, nodes: ["rca"] },
  { label: "Validate findings", icon: ShieldCheck, nodes: ["validation"] },
  { label: "Report outcome", icon: FileText, nodes: ["report", "escalation", "no_incident"] }
];

export default function ProgressBar({ job, events, connection }) {
  const completedNodes = new Set(events.filter(event => event.event_type === "node_completed").map(event => event.node));
  const running = job.status === "RUNNING";
  const stopped = ["FAILED", "INTERRUPTED"].includes(job.status);
  const done = stages.map(({ nodes }, index) =>
    nodes.some(node => completedNodes.has(node)) || (index === stages.length - 1 && job.status === "SUCCEEDED"));
  const next = running ? done.indexOf(false) : -1;
  const progress = Math.max(0, Math.min(100, Number(job.progress) || 0));
  const status = running ? (connection === "connected" ? "Live updates" : "Connecting to live updates")
    : job.status === "SUCCEEDED" ? "Run complete" : stopped ? "Run stopped" : "Waiting to start";

  return (
    <section className="investigation-panel investigation-workflow" aria-labelledby="investigation-workflow">
      <header className="investigation-panel-heading">
        <div>
          <h3 id="investigation-workflow">Investigation progress</h3>
          <p className="investigation-muted" role="status">{status}</p>
        </div>
        <strong className="investigation-percent">{progress}%</strong>
      </header>
      <div className="investigation-meter" role="progressbar" aria-label="Investigation progress"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
        <span style={{ width: `${progress}%` }} />
      </div>
      <ol className="investigation-stages" aria-label="Investigation stages">
        {stages.map(({ label, icon: StageIcon }, index) => {
          const complete = done[index];
          const current = index === next;
          const state = complete ? "Complete" : current ? "Next milestone" :
            job.status === "SUCCEEDED" && job.result?.status === "NO_INCIDENT" ? "Skipped" :
            job.status === "SUCCEEDED" ? "Not recorded" : stopped ? "Not reached" : "Pending";
          const Icon = complete ? Check : current ? Circle : StageIcon;

          return (
            <li key={label} className={`investigation-stage${complete ? " is-complete" : current ? " is-next" : ""}`}
              aria-current={current ? "step" : undefined}>
              <span className="investigation-stage-icon"><Icon size={16} aria-hidden="true" /></span>
              <span className="investigation-stage-label">{label}</span>
              <span className="investigation-stage-state">{state}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
