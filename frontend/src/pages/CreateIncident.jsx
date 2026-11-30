import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { incidentApi } from "../api/incidentApi";
import { getErrorMessage } from "../api/client";

import ErrorMessage from "../components/common/ErrorMessage";

export default function CreateIncident() {
  const navigate = useNavigate();

  const [service, setService] = useState("");
  const [logs, setLogs] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();

    setBusy(true);
    setError("");

    try {
      const response = await incidentApi.create({
        service_name: service.trim(),
        logs
      });

      navigate(
        `/incidents/${response.data.incident_id}`
      );
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <h2 className="text-2xl font-bold">
        Create Incident
      </h2>

      <ErrorMessage message={error} />

      <form
        className="panel space-y-5"
        onSubmit={handleSubmit}
      >
        <div>
          <label htmlFor="service">
            Service Name
          </label>

          <input
            id="service"
            className="field mt-2"
            value={service}
            onChange={e => setService(e.target.value)}
            required
          />
        </div>

        <div>
          <label htmlFor="logs">
            Application Logs
          </label>

          <textarea
            id="logs"
            className="field mt-2 font-mono"
            rows={12}
            value={logs}
            onChange={e => setLogs(e.target.value)}
            required
          />
        </div>

        <button
          type="submit"
          disabled={busy}
          className="btn-primary"
        >
          {busy ? "Creating..." : "Create Incident"}
        </button>
      </form>
    </div>
  );
}