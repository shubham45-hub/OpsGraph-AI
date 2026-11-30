import {
  Activity, AlertTriangle, ArrowUpRight, BarChart3, CheckCircle2, CircleDot, Layers3, RefreshCw
} from "lucide-react";

import { Link } from "react-router-dom";
import { incidentApi } from "../api/incidentApi";
import { useApi } from "../hooks/useApi";
import Loading from "../components/common/Loading";
import ErrorMessage from "../components/common/ErrorMessage";
import "./Dashboard.css";

const priorities = [
  { key: "P1", label: "Critical", color: "#fb7185" },
  { key: "P2", label: "High", color: "#fbbf24" },
  { key: "P3", label: "Medium", color: "#60a5fa" },
  { key: "P4", label: "Low", color: "#94a3b8" }
];

const statuses = [
  { key: "SUCCEEDED", label: "Succeeded", color: "#34d399" },
  { key: "RUNNING", label: "Running", color: "#60a5fa" },
  { key: "QUEUED", label: "Queued", color: "#a78bfa" },
  { key: "FAILED", label: "Failed", color: "#fb7185" },
  { key: "INTERRUPTED", label: "Interrupted", color: "#fbbf24" }
];

const number = new Intl.NumberFormat();

function StatCard({ title, value, icon: Icon, tone, to }) {
  return (
    <Link to={to} className={`dashboard-stat dashboard-stat--${tone}`}>
      <span className="dashboard-stat-icon"><Icon size={18} aria-hidden="true" /></span>
      <div>
        <p className="dashboard-stat-label">{title}</p>
        <p className="dashboard-stat-value">{number.format(value)}</p>
      </div>
      <ArrowUpRight className="dashboard-stat-arrow" size={15} aria-hidden="true" />
    </Link>
  );
}

function ChartHeading({ id, icon: Icon, title, detail }) {
  return (
    <div className="dashboard-chart-heading">
      <span><Icon size={18} aria-hidden="true" /></span>
      <div>
        <h3 id={id}>{title}</h3>
        {detail && <p>{detail}</p>}
      </div>
    </div>
  );
}

function PriorityChart({ counts }) {
  const largest = Math.max(1, ...priorities.map(({ key }) => counts[key] ?? 0));

  return (
    <section className="dashboard-chart" aria-labelledby="dashboard-priority">
      <ChartHeading id="dashboard-priority" icon={BarChart3} title="Incidents by priority"
        detail="Incident counts across severity levels" />
      <ul className="dashboard-priorities">
        {priorities.map(({ key, label, color }) => {
          const count = counts[key] ?? 0;
          return (
            <li className="dashboard-priority" key={key} style={{ "--series-color": color }}>
              <span className="dashboard-priority-code">{key}</span>
              <span className="dashboard-priority-name">{label}</span>
              <span className="dashboard-priority-track" aria-hidden="true">
                <span style={{ width: `${count / largest * 100}%` }} />
              </span>
              <strong className="dashboard-chart-number">{number.format(count)}</strong>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function InvestigationChart({ counts }) {
  const palette = new Map(statuses.map(status => [status.key, status]));
  const series = [
    ...statuses,
    ...Object.keys(counts).filter(key => !palette.has(key)).map(key => ({
      key, label: key.toLowerCase().replaceAll("_", " "), color: "#94a3b8"
    }))
  ].map(status => ({ ...status, count: counts[status.key] ?? 0 }));
  const total = series.reduce((sum, item) => sum + item.count, 0);
  let end = 0;
  const segments = series.filter(item => item.count > 0).map(({ count, color }) => {
    const start = end;
    end += count / total * 100;
    return `${color} ${start}% ${Math.min(100, end)}%`;
  });
  const ring = segments.length ? `conic-gradient(${segments.join(", ")})` : undefined;

  return (
    <section className="dashboard-chart" aria-labelledby="dashboard-investigations">
      <ChartHeading id="dashboard-investigations" icon={CircleDot} title="Investigation status"
        detail={total ? "All investigation jobs by outcome" : "No investigation jobs yet"} />
      <div className="dashboard-investigation-body">
        <div className="dashboard-ring" style={{ background: ring }}>
          <div className="dashboard-ring-center">
            <strong>{number.format(total)}</strong>
            <span>{total === 1 ? "job" : "total jobs"}</span>
          </div>
        </div>
        <ul className="dashboard-statuses">
          {series.map(({ key, label, count, color }) => (
            <li key={key}>
              <span className="dashboard-status-dot" style={{ backgroundColor: color }} aria-hidden="true" />
              <span className="dashboard-status-label">{label}</span>
              <strong className="dashboard-chart-number">{number.format(count)}</strong>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export default function Dashboard() {
  const { data, loading, error, reload } = useApi(incidentApi.stats);

  if (loading) return <Loading />;
  if (error) return <ErrorMessage message={error} retry={reload} />;

  const priorityCounts = data.by_priority ?? {};
  const jobCounts = data.jobs ?? {};
  const activeJobs = (jobCounts.QUEUED ?? 0) + (jobCounts.RUNNING ?? 0);

  return (
    <div className="operations-dashboard">
      <header className="dashboard-hero">
        <div>
          <h2>Operations overview</h2>
          <p>Track incident severity and investigation progress.</p>
        </div>
        <button type="button" className="dashboard-refresh" onClick={reload}>
          <RefreshCw size={15} aria-hidden="true" /> Refresh
        </button>
      </header>

      <div className="dashboard-stats">
        <StatCard title="Total incidents" value={data.total_incidents} icon={Layers3} tone="blue" to="/incidents" />
        <StatCard title="Critical incidents" value={priorityCounts.P1 ?? 0} icon={AlertTriangle} tone="rose" to="/incidents?priority=P1" />
        <StatCard title="Active investigations" value={activeJobs} icon={Activity} tone="violet" to="/investigations" />
        <StatCard title="Resolved incidents" value={data.by_status?.RESOLVED ?? 0} icon={CheckCircle2} tone="green" to="/incidents?status=RESOLVED" />
      </div>

      <div className="dashboard-charts">
        <PriorityChart counts={priorityCounts} />
        <InvestigationChart counts={jobCounts} />
      </div>
    </div>
  );
}
