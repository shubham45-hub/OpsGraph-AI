import { useState } from "react";
import { Activity, Check, ChevronLeft, ChevronRight, Clock3, TriangleAlert } from "lucide-react";

const pageSize = 5;
const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });
const eventLabels = {
  job_queued: "Investigation queued",
  job_started: "Investigation started",
  job_finished: "Investigation finished",
  job_interrupted: "Investigation interrupted"
};
const nodeLabels = {
  detection: "Detection",
  triage: "Triage",
  collect_evidence: "Evidence collection",
  supervisor: "Workflow routing",
  monitoring: "System monitoring",
  rag: "Knowledge search",
  rca: "Root cause analysis",
  validation: "Evidence validation",
  report: "Report prepared",
  escalation: "Escalation prepared",
  no_incident: "No incident detected"
};

export default function AgentTimeline({ events = [], live }) {
  const [cursors, setCursors] = useState([null]);
  const before = cursors.at(-1);
  const matching = before === null ? events : events.filter(event => event.event_id < before);
  const visible = matching.slice(-pageSize).reverse();
  const older = matching.length > pageSize;

  return (
    <section className="investigation-panel investigation-activity" aria-labelledby="investigation-activity">
      <header className="investigation-panel-heading">
        <h3 id="investigation-activity">Agent activity</h3>
        <span className="investigation-pill">{events.length} {events.length === 1 ? "event" : "events"}</span>
      </header>
      <div className="investigation-activity-content">
        {visible.length === 0 ? (
          <p className="investigation-muted">{live ? "Waiting for agent activity…" : "No activity recorded."}</p>
        ) : (
          <ol className="investigation-event-list">
            {visible.map(event => {
              const stopped = event.event_type === "job_interrupted" ||
                ["FAILED", "INTERRUPTED"].includes(event.payload?.status);
              const node = event.event_type === "node_completed";
              const Icon = stopped ? TriangleAlert : node ? Check : event.event_type === "job_queued" ? Clock3 : Activity;
              const label = nodeLabels[event.node] ?? eventLabels[event.event_type] ??
                (event.node || event.event_type).replaceAll("_", " ");
              const time = new Date(event.created_at);
              return (
                <li key={event.event_id}>
                  <span className={`investigation-event-icon${stopped ? " investigation-event-icon--stopped" : ""}`}>
                    <Icon size={15} aria-hidden="true" />
                  </span>
                  <strong>{label}</strong>
                  {Number.isFinite(time.valueOf()) && <time dateTime={event.created_at}>{timeFormat.format(time)}</time>}
                </li>
              );
            })}
          </ol>
        )}
      </div>
      <footer className="investigation-activity-footer">
        <span>{before === null ? "Most recent events" : "Earlier events"}</span>
        <span className="investigation-pager">
          <button type="button" disabled={before === null}
            onClick={() => setCursors(values => values.slice(0, -1))}><ChevronLeft size={15} aria-hidden="true" /> Newer</button>
          <button type="button" disabled={!older}
            onClick={() => setCursors(values => [...values, visible.at(-1).event_id])}>Older <ChevronRight size={15} aria-hidden="true" /></button>
        </span>
      </footer>
    </section>
  );
}
