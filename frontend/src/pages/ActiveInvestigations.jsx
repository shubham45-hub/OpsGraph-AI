import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, ArrowLeft, RefreshCw } from "lucide-react";

import { jobApi } from "../api/jobApi";
import { useApi } from "../hooks/useApi";
import ErrorMessage from "../components/common/ErrorMessage";
import Loading from "../components/common/Loading";
import StatusBadge from "../components/common/StatusBadge";

const pageSize = 20;

export default function ActiveInvestigations() {
  const [page, setPage] = useState(0);
  const fetchJobs = useCallback(() => jobApi.active({ limit: pageSize + 1, offset: page * pageSize }), [page]);
  const { data, loading, error, reload } = useApi(fetchJobs);
  const jobs = data?.slice(0, pageSize) ?? [];

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <Link to="/" className="inline-flex items-center gap-2 text-sm text-blue-700 dark:text-blue-300">
        <ArrowLeft size={16} aria-hidden="true" /> Overview
      </Link>
      <section className="panel space-y-4" aria-labelledby="active-investigations">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="active-investigations" className="flex items-center gap-2 text-xl font-bold">
              <Activity size={20} aria-hidden="true" /> Active investigations
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400">Queued and running investigations.</p>
          </div>
          <button type="button" className="btn-secondary inline-flex items-center gap-2 text-sm" onClick={reload} disabled={loading}>
            <RefreshCw size={15} aria-hidden="true" /> Refresh
          </button>
        </header>
        {loading ? <Loading /> : error ? <ErrorMessage message={error} retry={reload} /> : (
          <>
            {jobs.length === 0 ? <p className="rounded-lg bg-slate-100 px-4 py-3 text-sm dark:bg-slate-800">
              {page ? "No active investigations on this page." : "No investigations are queued or running."}
            </p> : (
              <ul className="divide-y divide-slate-200 dark:divide-slate-800">
                {jobs.map(job => (
                  <li key={job.job_id}>
                    <Link to={`/investigations/${job.job_id}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg p-3 hover:bg-slate-100 dark:hover:bg-slate-800">
                      <span className="min-w-0">
                        <strong className="block text-sm">View investigation</strong>
                        <span className="break-all text-xs text-slate-600 dark:text-slate-400">{job.incident_id}</span>
                      </span>
                      <span className="flex items-center gap-2 text-sm"><StatusBadge value={job.status} /> {job.progress}%</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            {(page > 0 || data?.length > pageSize) && (
              <div className="flex gap-2">
                <button type="button" className="btn-secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
                <button type="button" className="btn-secondary" disabled={data.length <= pageSize} onClick={() => setPage(page + 1)}>Next</button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
