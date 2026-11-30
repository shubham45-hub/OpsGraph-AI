import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getErrorMessage } from "../../api/client";
import { remediationApi, scenarios } from "../../api/remediationApi";
import ErrorMessage from "../common/ErrorMessage";

export default function StartRemediation({ jobId }) {
  const [scenario, setScenario] = useState("recoverable");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function start(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const { data } = await remediationApi.start(jobId, scenario);
      navigate(`/remediations/${data.id}`);
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="panel space-y-3">
      <h3 className="font-semibold">Remediation review</h3>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Propose a simulated plan using this investigation’s evidence.
      </p>
      <form onSubmit={start} className="flex flex-wrap items-end gap-3">
        <label className="space-y-1 text-sm">
          <span>Simulation scenario</span>
          <select className="field" value={scenario}
            onChange={event => setScenario(event.target.value)} disabled={submitting}>
            {Object.entries(scenarios).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <button className="btn-primary" disabled={submitting}>
          {submitting ? "Opening…" : "Open remediation workflow"}
        </button>
        <Link className="btn-secondary" to={`/remediations?job=${encodeURIComponent(jobId)}`}>
          View reviews
        </Link>
      </form>
      <ErrorMessage message={error} />
    </section>
  );
}
