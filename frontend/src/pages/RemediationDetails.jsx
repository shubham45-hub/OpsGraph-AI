import { Activity, ArrowLeft, ChevronDown, ClipboardList, FlaskConical } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getErrorMessage } from "../api/client";
import { permissions, useAuth } from "../context/sessionContext";
import { remediationApi, scenarios } from "../api/remediationApi";
import ErrorMessage from "../components/common/ErrorMessage";
import Loading from "../components/common/Loading";
import { eventLabels, useRemediationStream } from "../hooks/useRemediationStream";

import "./RemediationDetails.css";

const actions = {
  inspect_health: "Inspect simulated health",
  reset_connection_pool: "Reset simulated connection pool",
  restart_worker: "Restart simulated worker"
};

function DecisionForm({ run, refresh }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const review = run.review;

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const decision = event.nativeEvent.submitter?.value;
    if (!decision) return;
    setBusy(true);
    setError("");
    try {
      await remediationApi.decide(run.id, {
        decision,
        reason: data.get("reason").trim(),
        review_id: review.review_id,
        plan_version: review.plan_version
      });
      refresh();
    } catch (error) {
      setError(getErrorMessage(error));
      if (error.response?.status === 409) refresh();
      setBusy(false);
    }
  }

  return (
    <section className="remediation-panel space-y-3" aria-labelledby="decision-heading">
      <h3 id="decision-heading" className="font-semibold">Review plan v{review.plan_version}</h3>
      <p className="text-sm">Revisions remaining {review.revisions_remaining}.</p>
      <ErrorMessage message={error} />
      <form className="space-y-3" onSubmit={submit}>
        <p className="text-sm">Your signed-in account will be recorded with this decision.</p>
        <label className="block space-y-1 text-sm">
          <span>Decision reason or revision instructions</span>
          <textarea name="reason" className="field" required maxLength={600} rows={3} />
        </label>
        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn-primary" value="approve" disabled={busy}>
            Approve simulation
          </button>
          <button type="submit" className="btn-secondary" value="revise"
            disabled={busy || review.revisions_remaining === 0}>
            Request revision
          </button>
          <button type="submit" className="btn-secondary text-red-600 dark:text-red-400"
            value="reject" disabled={busy}>
            Reject plan
          </button>
        </div>
        {busy && <p role="status" className="text-sm">Recording decision…</p>}
      </form>
    </section>
  );
}

function Plan({ run }) {
  const { plan } = run;
  return (
    <section className="remediation-panel remediation-plan">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="remediation-heading"><ClipboardList size={18} aria-hidden="true" /> Proposed plan v{plan.version}</h3>
        <span className={`remediation-risk remediation-risk--${plan.risk}`}>
          {plan.risk} risk
        </span>
      </div>
      <p className="remediation-copy">{plan.summary}</p>
      {plan.source === "read_only_fallback" && (
        <p className="text-sm text-amber-700 dark:text-amber-300">
          Ollama did not return a usable grounded plan. This plan only reads fixture metrics.
        </p>
      )}
      <ol className="remediation-plan-steps">
        {plan.steps.map((step, index) => (
          <li className="remediation-step" key={step.action}>
            <div className="remediation-step-header">
              <span className="remediation-step-number" aria-hidden="true">{index + 1}</span>
              <h4>{step.label}</h4>
              <span className={`remediation-risk remediation-risk--${step.risk}`}>{step.risk} risk</span>
            </div>
            <p className="remediation-copy">{step.rationale}</p>
            <dl className="remediation-step-details">
              <dt>Impact</dt><dd>{step.impact}</dd>
              <dt>Rollback</dt><dd>{step.rollback}</dd>
            </dl>
          </li>
        ))}
      </ol>
      <details className="remediation-disclosure">
        <summary>Cited evidence <ChevronDown size={16} aria-hidden="true" /></summary>
        <ul className="remediation-citations">
          {run.evidence.filter(item => plan.evidence_ids.includes(item.id)).map(item => (
            <li className="break-all" key={item.id}>{item.id} · {item.source}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}

function Outcome({ run }) {
  const { verification, rollback_result: rollback, metrics } = run;
  if (!verification && !rollback && !run.needs_escalation) return null;

  return (
    <section className="remediation-panel space-y-2">
      <h3 className="font-semibold">Simulation outcome</h3>
      {verification && <p>Recovery checks {verification.passed ? "passed" : "failed"}.</p>}
      {verification && (
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>Pool usage {verification.metrics.pool_percent}% · target at most 75%</li>
          <li>Error rate {verification.metrics.error_percent}% · target at most 2%</li>
        </ul>
      )}
      {rollback && (
        <>
          <p>{rollback.baseline_restored ? "Fixture baseline restored." : "Fixture baseline differs."}</p>
          <p className="text-sm">
            Reverted steps {rollback.reverted_actions.map(action => actions[action]).join(", ") || "none"}.
          </p>
        </>
      )}
      {metrics && <p className="text-sm">Final fixture pool {metrics.pool_percent}% · errors {metrics.error_percent}%</p>}
      {run.needs_escalation && <p className="font-medium">Manual escalation required.</p>}
    </section>
  );
}

function Timeline({ events, connection }) {
  const [cursors, setCursors] = useState([null]);
  const before = cursors.at(-1);
  const matching = before === null ? events : events.filter(event => event.event_id < before);
  const visible = matching.slice(-6).reverse();

  return (
    <section className="remediation-panel space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="remediation-heading"><Activity size={18} aria-hidden="true" /> Audit timeline</h3>
        <span role="status" className="remediation-tag">{connection}</span>
      </div>
      {events.length === 0 && <p className="remediation-copy">Waiting for events…</p>}
      <ol className="remediation-events">
        {visible.map(event => {
          const label = eventLabels[event.event_type] ?? event.event_type.replaceAll("_", " ");
          const { reviewer, decision, reason, action } = event.payload ?? {};
          const time = new Date(event.created_at);
          return (
            <li key={event.event_id}>
              <details className="remediation-disclosure">
                <summary>
                  <span><strong>{label}</strong>
                    <time dateTime={event.created_at}>{time.toLocaleString()}</time>
                  </span>
                  <ChevronDown size={16} aria-hidden="true" />
                </summary>
                {reviewer && (
                  <div className="remediation-event-detail">
                    <strong className="capitalize">{decision}</strong>
                    <p>{reason}</p>
                    <p className="remediation-copy">Reviewer <code>{reviewer}</code></p>
                  </div>
                )}
                {action && <p className="remediation-event-detail">{actions[action] ?? action}</p>}
                {!reviewer && !action && <p className="remediation-event-detail">Event {event.event_id}</p>}
              </details>
            </li>
          );
        })}
      </ol>
      {(before !== null || matching.length > visible.length) && (
        <footer className="remediation-pagination">
          <span>{before === null ? "Latest events" : "Earlier events"}</span>
          <div>
            <button type="button" className="btn-secondary" disabled={before === null}
              onClick={() => setCursors(values => values.slice(0, -1))}>Newer</button>
            <button type="button" className="btn-secondary" disabled={matching.length <= visible.length}
              onClick={() => setCursors(values => [...values, visible.at(-1).event_id])}>Older</button>
          </div>
        </footer>
      )}
    </section>
  );
}

function RunDetails({ runId }) {
  const { run, events, error, connection, refresh } = useRemediationStream(runId);
  const { can } = useAuth();
  if (!run) return error ? <ErrorMessage message={error} retry={refresh} /> : <Loading />;

  return (
    <div className="remediation-workspace">
      <Link className="remediation-link" to="/remediations">
        <ArrowLeft size={16} aria-hidden="true" /> Remediation approvals
      </Link>
      <header className="remediation-hero">
        <div className="remediation-hero-tags">
          <span className="remediation-tag"><FlaskConical size={14} aria-hidden="true" /> Simulation only</span>
          <span className="remediation-tag capitalize" role="status">{run.status.toLowerCase().replaceAll("_", " ")}</span>
        </div>
        <h2>{run.service_name} remediation</h2>
        <p>{scenarios[run.scenario]}</p>
        {run.probable_root_cause && <p className="text-sm">{run.probable_root_cause}</p>}
        <Link className="remediation-link"
          to={`/investigations/${encodeURIComponent(run.job_id)}`}>
          View source investigation
        </Link>
      </header>
      <ErrorMessage message={error} retry={refresh} />
      {run.plan && <Plan run={run} />}
      {run.review && can(permissions.review) && (
        <DecisionForm key={run.review.review_id} run={run} refresh={refresh} />
      )}
      <Outcome run={run} />
      <Timeline events={events} connection={connection} />
    </div>
  );
}

export default function RemediationDetails() {
  const { runId } = useParams();
  return <RunDetails key={runId} runId={runId} />;
}
