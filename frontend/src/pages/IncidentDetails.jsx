import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Activity, ArrowLeft, ChevronDown, Clock3, FileText, ListChecks, SlidersHorizontal } from "lucide-react";

import { incidentApi } from "../api/incidentApi";
import { jobApi } from "../api/jobApi";
import { getErrorMessage } from "../api/client";
import { useApi } from "../hooks/useApi";
import { permissions, useAuth } from "../context/sessionContext";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import RCAReport from "../components/investigation/RCAReport";
import "./IncidentDetails.css";

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function readable(status) {
  return status?.toLowerCase().replaceAll("_", " ") ?? "unknown";
}

function DateTime({ value }) {
  if (!value) return null;
  const date = new Date(value);
  return <time dateTime={value}>{Number.isNaN(date.valueOf()) ? value : dateFormat.format(date)}</time>;
}

function SectionTitle({ icon: Icon, children }) {
  return <span className="incident-section-title"><Icon size={17} aria-hidden="true" /> {children}</span>;
}

function History({ entries }) {
  if (!entries?.length) return <p className="incident-muted">No status changes recorded.</p>;

  return (
    <ol className="incident-history">
      {entries.toReversed().map(entry => (
        <li key={entry.id}>
          <div>
            {entry.old_status && <span className="incident-muted">{readable(entry.old_status)} → </span>}
            <strong>{readable(entry.new_status)}</strong>
          </div>
          <DateTime value={entry.changed_at} />
        </li>
      ))}
    </ol>
  );
}

export default function IncidentDetails() {
  const { id } = useParams();
  return <IncidentWorkspace key={id} id={id} />;
}

function IncidentWorkspace({ id }) {
  const navigate = useNavigate();
  const { can } = useAuth();
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [reason, setReason] = useState("");

  const fetchIncident = useCallback(() => incidentApi.get(id), [id]);
  const fetchHistory = useCallback(() => incidentApi.history(id), [id]);
  const fetchReports = useCallback(() => incidentApi.investigations(id), [id]);
  const incident = useApi(fetchIncident);
  const history = useApi(fetchHistory);
  const reports = useApi(fetchReports);

  async function perform(action) {
    setBusy(true);
    setActionError("");
    try {
      await action();
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function investigate() {
    return perform(async () => {
      const response = await jobApi.create(id);
      navigate(`/investigations/${response.data.job_id}`);
    });
  }

  function updateStatus(status) {
    if (!reason.trim()) {
      setActionError("Enter a reason first.");
      return;
    }
    return perform(async () => {
      await incidentApi.updateStatus(id, { status, reason: reason.trim() });
      setReason("");
      incident.reload();
      history.reload();
    });
  }

  function deleteIncident() {
    if (!window.confirm("Delete this incident?")) return;
    return perform(async () => {
      await incidentApi.remove(id);
      navigate("/incidents");
    });
  }

  if (incident.loading) return <Loading />;
  if (incident.error) return <ErrorMessage message={incident.error} retry={incident.reload} />;

  const data = incident.data;
  const logLines = data.logs?.split(/\r?\n/) ?? [];
  const firstLines = logLines.slice(0, 4).join("\n");
  const shortened = logLines.length > 4 || firstLines.length > 340;
  const preview = shortened ? `${firstLines.slice(0, 340).trimEnd()}…` : firstLines;

  return (
    <div className="incident-workspace">
      <Link to="/incidents" className="incident-back">
        <ArrowLeft size={16} aria-hidden="true" /> All incidents
      </Link>

      <header className="incident-hero">
        <div className="incident-hero-body">
          <div className="incident-tags">
            <span className={`incident-priority incident-priority--${data.priority?.toLowerCase()}`}>{data.priority}</span>
            <span className="incident-status">{readable(data.status)}</span>
          </div>
          <h2>{data.service_name}</h2>
          <p className="incident-id">{id}</p>
          {data.created_at && <p className="incident-created"><Clock3 size={14} aria-hidden="true" /> <DateTime value={data.created_at} /></p>}
        </div>
        {can(permissions.investigate) && (
          data.can_start_investigation ? (
            <button type="button" disabled={busy} onClick={investigate} className="incident-primary">
              <Activity size={16} aria-hidden="true" /> Start AI investigation
            </button>
          ) : data.status === "AWAITING_REVIEW" && (
            <a href="#incident-reports" className="incident-primary">Review investigation</a>
          )
        )}
      </header>

      <ErrorMessage message={actionError} />

      <div className="incident-grid">
        <section className="incident-panel incident-reports" aria-labelledby="incident-reports">
          <div className="incident-panel-heading">
            <h3 id="incident-reports"><SectionTitle icon={ListChecks}>Previous investigations</SectionTitle></h3>
            {Array.isArray(reports.data) && reports.data.length > 0 && (
              <span className="incident-count">{reports.data.length} {reports.data.length === 1 ? "report" : "reports"}</span>
            )}
          </div>
          {reports.error ? <ErrorMessage message={reports.error} retry={reports.reload} />
            : reports.loading ? <Loading /> : <RCAReport result={reports.data} compact />}
        </section>

        <section className="incident-panel" aria-labelledby="incident-logs">
          <div className="incident-panel-heading">
            <h3 id="incident-logs"><SectionTitle icon={FileText}>Application logs</SectionTitle></h3>
          </div>
          <pre className="incident-log">{preview || "No application logs."}</pre>
          {shortened && (
            <details className="incident-disclosure">
              <summary>View full logs <ChevronDown size={16} aria-hidden="true" /></summary>
              <pre className="incident-log incident-log--full" tabIndex={0} aria-label="Full application logs">{data.logs}</pre>
            </details>
          )}
        </section>

        <div className="incident-utilities">
          <div className="incident-panel incident-collapsible">
            <details className="incident-disclosure">
              <summary><SectionTitle icon={Clock3}>Incident history</SectionTitle><ChevronDown size={16} aria-hidden="true" /></summary>
              {history.error ? <ErrorMessage message={history.error} retry={history.reload} />
                : history.loading ? <Loading /> : <History entries={history.data} />}
            </details>
          </div>

          {can(permissions.update) && (
            <div className="incident-panel incident-collapsible">
              <details className="incident-disclosure">
                <summary><SectionTitle icon={SlidersHorizontal}>Update incident status</SectionTitle><ChevronDown size={16} aria-hidden="true" /></summary>
                <label className="incident-reason">
                  <span>Reason for status change</span>
                  <input className="field" value={reason}
                    placeholder="e.g. Verified checkout errors returned to normal."
                    onChange={event => setReason(event.target.value)} />
                </label>
                <div className="incident-actions">
                  <button type="button" disabled={busy} className="btn-primary" onClick={() => updateStatus("RESOLVED")}>Mark resolved</button>
                  <button type="button" disabled={busy} className="btn-secondary" onClick={() => updateStatus("CLOSED")}>Close incident</button>
                  {can(permissions.remove) && (
                    <button type="button" disabled={busy} className="incident-delete" onClick={deleteIncident}>Delete incident</button>
                  )}
                </div>
              </details>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
