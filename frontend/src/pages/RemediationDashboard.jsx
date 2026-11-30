import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getErrorMessage } from "../api/client";
import { remediationApi, scenarios } from "../api/remediationApi";
import ErrorMessage from "../components/common/ErrorMessage";
import Loading from "../components/common/Loading";

const PAGE_SIZE = 20;

function RunList({ jobId }) {
  const [query, setQuery] = useState({ page: 0 });
  const [result, setResult] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    remediationApi.list({
      job_id: jobId || undefined,
      limit: PAGE_SIZE + 1,
      offset: query.page * PAGE_SIZE
    }, controller.signal).then(({ data }) => {
      if (!controller.signal.aborted) setResult({ query, data });
    }).catch(error => {
      if (!controller.signal.aborted) setResult({ query, error: getErrorMessage(error) });
    });
    return () => controller.abort();
  }, [jobId, query]);

  const current = result?.query === query ? result : null;
  const refresh = () => setQuery(previous => ({ ...previous }));

  return (
    <section className="panel space-y-4" aria-label="Remediation workflows">
      <button type="button" className="btn-secondary" onClick={refresh}>Refresh</button>
      {!current && <Loading />}
      {current?.error && <ErrorMessage message={current.error} retry={refresh} />}
      {current?.data?.length === 0 && <p>No remediation workflows found.</p>}
      {current?.data?.length > 0 && (
        <ul className="divide-y divide-slate-200 dark:divide-slate-800">
          {current.data.slice(0, PAGE_SIZE).map(run => (
            <li key={run.id}>
              <Link to={`/remediations/${run.id}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-md p-3
                           hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-blue-500
                           dark:hover:bg-slate-800">
                <span>
                  <span className="block font-semibold">{run.service_name}</span>
                  <span className="text-sm text-slate-500 dark:text-slate-400">
                    {scenarios[run.scenario]}
                  </span>
                </span>
                <span className="text-sm capitalize">
                  {run.status.toLowerCase().replaceAll("_", " ")}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        {query.page > 0 && (
          <button className="btn-secondary" onClick={() => setQuery({ page: query.page - 1 })}>
            Previous page
          </button>
        )}
        {current?.data?.length > PAGE_SIZE && (
          <button className="btn-secondary" onClick={() => setQuery({ page: query.page + 1 })}>
            Next page
          </button>
        )}
      </div>
    </section>
  );
}

export default function RemediationDashboard() {
  const [params] = useSearchParams();
  const jobId = params.get("job");
  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Remediation approvals</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Review proposed plans and open the audit trail for each simulation.
      </p>
      {jobId && (
        <Link className="inline-block text-blue-600 underline dark:text-blue-400" to="/remediations">
          Show all investigations
        </Link>
      )}
      <RunList key={jobId ?? ""} jobId={jobId} />
    </div>
  );
}
