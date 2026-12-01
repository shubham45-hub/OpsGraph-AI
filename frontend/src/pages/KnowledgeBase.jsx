import { useState } from "react";

import { knowledgeApi } from "../api/knowledgeApi";
import { getErrorMessage } from "../api/client";
import { useDemoScenarios } from "../hooks/useDemoScenarios";
import { useApi } from "../hooks/useApi";
import { permissions, useAuth } from "../context/sessionContext";

import ErrorMessage from "../components/common/ErrorMessage";
import EvidencePanel from "../components/investigation/EvidencePanel";

export default function KnowledgeBase() {
  const stats = useApi(knowledgeApi.stats);
  const { can } = useAuth();
  const { cloudDemo, scenarios, scenarioError } = useDemoScenarios();

  const [query, setQuery] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [results, setResults] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function execute(action) {
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await action();
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function ingestDocuments() {
    return execute(async () => {
      await knowledgeApi.ingest();

      setMessage("Document ingestion completed.");

      stats.reload();
    });
  }

  function ingestHistory() {
    return execute(async () => {
      await knowledgeApi.ingestHistory();

      setMessage("Historical incident ingestion completed.");

      stats.reload();
    });
  }

  function searchKnowledge(event) {
    event.preventDefault();

    return execute(async () => {
      const response = await knowledgeApi.search({
        query: query.trim(),
        top_k: 4,
        source_type: sourceType || null
      });

      const data = response.data;

      const items = Array.isArray(data)
        ? data
        : data.results || data.documents || [];

      setResults(items);

      setMessage(`${items.length} results retrieved.`);
    });
  }

  return (
    <div className="space-y-5">
      <h2 className="text-2xl font-bold">
        RAG Knowledge Base
      </h2>

      <ErrorMessage message={error || scenarioError || stats.error} />

      {message && (
        <p role="status" className="text-green-500">
          {message}
        </p>
      )}

      <div className="panel space-y-4">
        <h3 className="font-semibold">
          Knowledge Statistics
        </h3>

        <pre className="overflow-auto whitespace-pre-wrap">
          {JSON.stringify(stats.data, null, 2)}
        </pre>

        {!cloudDemo && can(permissions.knowledge) && (
          <>
            <p className="text-sm text-slate-500">
              Place approved documents inside the local knowledge_base directory before ingestion.
            </p>
            <div className="flex flex-wrap gap-3">
              <button disabled={busy} className="btn-primary" onClick={ingestDocuments}>
                Index Documents
              </button>
              <button disabled={busy} className="btn-secondary" onClick={ingestHistory}>
                Index Historical Incidents
              </button>
            </div>
          </>
        )}
      </div>

      {can(permissions.investigate) && (
        <form onSubmit={searchKnowledge} className="panel space-y-4">
          <h3 className="font-semibold">Semantic Knowledge Search</h3>
          {cloudDemo ? (
            <select aria-label="Synthetic search topic" className="field"
              value={query} onChange={event => setQuery(event.target.value)} required>
              <option value="">Select a search topic</option>
              {scenarios.map(item => <option key={item.key} value={item.query}>{item.label}</option>)}
            </select>
          ) : (
            <input aria-label="Search query" className="field" placeholder="Database connection pool exhausted..."
              value={query} onChange={event => setQuery(event.target.value)} required />
          )}
          <select className="field" value={sourceType} onChange={event => setSourceType(event.target.value)}>
            <option value="">All knowledge sources</option>
            <option value="runbooks">Runbooks</option>
            <option value="sops">SOPs</option>
            <option value="documents">Documents</option>
            <option value="historical_incident">Historical Incidents</option>
          </select>
          <button disabled={busy} className="btn-primary">{busy ? "Processing..." : "Search Knowledge"}</button>
        </form>
      )}

      {can(permissions.investigate) && (
        <div className="panel">
          <h3 className="mb-4 font-semibold">Retrieved Evidence</h3>
          <EvidencePanel evidence={results} />
        </div>
      )}
    </div>
  );
}