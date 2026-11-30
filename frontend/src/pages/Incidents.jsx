import {
  useCallback,
  useState
} from "react";

import { Link, useLocation } from "react-router-dom";

import { incidentApi } from "../api/incidentApi";
import { useApi } from "../hooks/useApi";

import StatusBadge from "../components/common/StatusBadge";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";

const PAGE_SIZE = 10;
const priorities = ["P1", "P2", "P3", "P4"];
const statuses = ["OPEN", "NEW", "INVESTIGATING", "AWAITING_REVIEW", "ESCALATED", "NO_INCIDENT", "FAILED", "RESOLVED", "CLOSED"];

export default function Incidents() {
  const { search } = useLocation();
  return <IncidentList key={search} params={new URLSearchParams(search)} />;
}

function IncidentList({ params }) {
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [priority, setPriority] = useState(() => priorities.includes(params.get("priority")) ? params.get("priority") : "");
  const [status, setStatus] = useState(() => statuses.includes(params.get("status")) ? params.get("status") : "");
  const [page, setPage] = useState(0);

  const fetchIncidents = useCallback(() => {
    return incidentApi.list({
      search: query || undefined,
      priority: priority || undefined,
      status: status || undefined,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE
    });
  }, [query, priority, status, page]);

  const {
    data,
    loading,
    error,
    reload
  } = useApi(fetchIncidents);

  function handleSearch(event) {
    event.preventDefault();
    setPage(0);
    setQuery(search.trim());
  }

  return (
    <div className="space-y-5">
      <div className="flex justify-between gap-3">
        <h2 className="text-2xl font-bold">
          Incidents
        </h2>

        <Link
          to="/incidents/new"
          className="btn-primary"
        >
          New Incident
        </Link>
      </div>

      <form
        onSubmit={handleSearch}
        className="panel grid gap-3 md:grid-cols-4"
      >
        <input
          className="field"
          placeholder="Search service..."
          aria-label="Search service"
          value={search}
          onChange={e => setSearch(e.target.value)}
        />

        <select
          className="field"
          aria-label="Priority"
          value={priority}
          onChange={e => {
            setPriority(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All priorities</option>

          {priorities.map(value => (
            <option key={value}>{value}</option>
          ))}
        </select>

        <select
          className="field"
          aria-label="Status"
          value={status}
          onChange={e => {
            setStatus(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All statuses</option>

          {statuses.map(value => (
            <option key={value}>{value}</option>
          ))}
        </select>

        <button className="btn-primary">
          Search
        </button>
      </form>

      <ErrorMessage message={error} retry={reload} />

      {loading ? <Loading /> : (
        <div className="panel overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-500/20">
                {[
                  "Service",
                  "Priority",
                  "Status",
                  "Created",
                  "Action"
                ].map(name => (
                  <th key={name} className="p-3">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {(data?.items || []).map(incident => (
                <tr
                  key={incident.incident_id}
                  className="border-b border-slate-500/10"
                >
                  <td className="p-3 font-medium">
                    {incident.service_name}
                  </td>

                  <td className="p-3">
                    <StatusBadge value={incident.priority} />
                  </td>

                  <td className="p-3">
                    <StatusBadge value={incident.status} />
                  </td>

                  <td className="p-3">
                    {new Date(
                      incident.created_at
                    ).toLocaleString()}
                  </td>

                  <td className="p-3">
                    <Link
                      className="text-blue-500"
                      to={`/incidents/${incident.incident_id}`}
                    >
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {!error && data?.items?.length === 0 && (
            <p className="p-5 text-center">
              No incidents found.
            </p>
          )}

          <div className="mt-5 flex items-center justify-between">
            <span>
              Total: {data?.total || 0}
            </span>

            <div className="flex items-center gap-3">
              <button
                className="btn-secondary"
                disabled={page === 0}
                onClick={() => setPage(p => p - 1)}
              >
                Previous
              </button>

              <span>{page + 1}</span>

              <button
                className="btn-secondary"
                disabled={
                  (page + 1) * PAGE_SIZE >=
                  (data?.total || 0)
                }
                onClick={() => setPage(p => p + 1)}
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}