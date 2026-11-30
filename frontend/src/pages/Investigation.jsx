import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, FileSearch, RotateCcw } from "lucide-react";

import { useJobStream } from "../hooks/useJobStream";
import { permissions, useAuth } from "../context/sessionContext";
import { jobApi } from "../api/jobApi";
import { getErrorMessage } from "../api/client";
import StatusBadge from "../components/common/StatusBadge";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import ProgressBar from "../components/investigation/ProgressBar";
import AgentTimeline from "../components/investigation/AgentTimeline";
import RCAReport from "../components/investigation/RCAReport";
import StartRemediation from "../components/investigation/StartRemediation";
import "./Investigation.css";

export default function Investigation() {
  const { jobId } = useParams();
  return <InvestigationDetails key={jobId} jobId={jobId} />;
}

function InvestigationDetails({ jobId }) {
  const navigate = useNavigate();
  const { can } = useAuth();
  const { job, events, connection, error } = useJobStream(jobId);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState("");

  async function retry() {
    setRetrying(true);
    setRetryError("");
    try {
      const response = await jobApi.retry(jobId);
      navigate(`/investigations/${response.data.job_id}`);
    } catch (error) {
      setRetryError(getErrorMessage(error));
    } finally {
      setRetrying(false);
    }
  }

  if (!job) return error ? <ErrorMessage message={error} /> : <Loading />;

  const success = job.status === "SUCCEEDED";
  const stopped = ["FAILED", "INTERRUPTED"].includes(job.status);
  const live = job.status === "QUEUED" || job.status === "RUNNING";
  const readyForRemediation = can(permissions.propose) && success &&
    job.result?.status === "AWAITING_REVIEW" && job.result?.report?.validation_passed === true;

  return (
    <div className="investigation-workspace">
      <Link className="investigation-back" to={`/incidents/${encodeURIComponent(job.incident_id)}`}>
        <ArrowLeft size={16} aria-hidden="true" /> Back to incident
      </Link>

      <header className="investigation-hero">
        <div>
          <h2>AI investigation</h2>
          <p className="investigation-job-id">Run {jobId}</p>
        </div>
        <div className="investigation-hero-status">
          <StatusBadge value={job.status} /> <span>Attempt {job.attempt}</span>
        </div>
      </header>

      <ErrorMessage message={error || retryError} />
      <ProgressBar job={job} events={events} connection={connection} />

      <div className="investigation-grid">
        <section className="investigation-panel investigation-report" aria-labelledby="investigation-report">
          <header className="investigation-panel-heading">
            <h3 id="investigation-report"><FileSearch size={18} aria-hidden="true" /> Investigation report</h3>
          </header>
          {success ? <RCAReport result={job.result} workspace /> : stopped ? (
            <div className="investigation-stopped">
              <ErrorMessage message={job.error || "Investigation stopped."} />
              {can(permissions.investigate) && (
                <button type="button" disabled={retrying || job.attempt >= 3} className="btn-primary" onClick={retry}>
                  <RotateCcw size={15} aria-hidden="true" /> {retrying ? "Submitting…" : "Retry investigation"}
                </button>
              )}
            </div>
          ) : (
            <p className="investigation-empty">Findings will appear here when the investigation completes.</p>
          )}
        </section>
        <AgentTimeline events={events} live={live} />
      </div>
      {readyForRemediation && <StartRemediation jobId={jobId} />}
    </div>
  );
}
