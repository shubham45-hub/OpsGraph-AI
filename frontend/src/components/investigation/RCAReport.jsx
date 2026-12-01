import { useState } from "react";
import { ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import EvidencePanel from "./EvidencePanel";

const evidencePageSize = 4;
const reportDate = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function getReport(result) {
  return result.report || result.rca_report || result.grounded_rca || result;
}

function getAnalysis(report) {
  return report.analysis ?? report.latest_analysis ?? report;
}

function CompactEvidence({ title, evidence }) {
  const [page, setPage] = useState(0);
  const first = page * evidencePageSize;
  const end = Math.min(first + evidencePageSize, evidence.length);

  return (
    <details className="incident-disclosure incident-report-section">
      <summary>{title} <span className="incident-count">{evidence.length}</span><ChevronDown size={15} aria-hidden="true" /></summary>
      <div className="incident-evidence-list">
        <EvidencePanel evidence={evidence.slice(first, end)} />
        {evidence.length > evidencePageSize && (
          <div className="incident-evidence-controls">
            <button type="button" aria-label={`Previous ${title.toLowerCase()} page`} disabled={page === 0}
              onClick={() => setPage(page - 1)}><ChevronLeft size={16} aria-hidden="true" /></button>
            <span role="status">{first + 1}–{end} of {evidence.length}</span>
            <button type="button" aria-label={`Next ${title.toLowerCase()} page`} disabled={end === evidence.length}
              onClick={() => setPage(page + 1)}><ChevronRight size={16} aria-hidden="true" /></button>
          </div>
        )}
      </div>
    </details>
  );
}

function ReportArchive({ reports }) {
  return (
    <div className="incident-archive">
      {reports.map((item, index) => {
        const report = getReport(item);
        const analysis = getAnalysis(report);
        const root = analysis.probable_root_cause ?? analysis.root_cause;
        const summary = [root, report.escalation_reason, report.reason, report.incident_summary, report.summary]
          .find(value => typeof value === "string" && value.trim());
        const date = new Date(item.created_at);
        const dateLabel = item.created_at && !Number.isNaN(date.valueOf()) ? reportDate.format(date) : null;

        return (
          <details key={item.investigation_id || index} name="incident-investigation-reports"
            className="incident-disclosure incident-report">
            <summary>
              <span className="incident-report-intro">
                <span className="incident-report-meta">
                  <strong>{index === 0 ? "Latest investigation" : `Investigation ${reports.length - index}`}</strong>
                  {item.status && <span className="incident-status">{item.status.toLowerCase().replaceAll("_", " ")}</span>}
                  {dateLabel && <time dateTime={item.created_at}>{dateLabel}</time>}
                </span>
                {summary && (
                  <span className="incident-report-preview">
                    {summary === root && <span>Probable root cause</span>}
                    <strong>{summary}</strong>
                  </span>
                )}
              </span>
              <ChevronDown size={17} aria-hidden="true" />
            </summary>
            <div className="incident-report-body"><RCAReport result={item} compact /></div>
          </details>
        );
      })}
    </div>
  );
}

function ReportValue({ value }) {
  if (value === null || value === undefined) {
    return <span>Not available</span>;
  }

  if (Array.isArray(value)) {
    return (
      <ul className="list-disc space-y-2 pl-5">
        {value.map((item, index) => (
          <li key={index}>
            {typeof item === "object"
              ? JSON.stringify(item)
              : String(item)}
          </li>
        ))}
      </ul>
    );
  }

  if (typeof value === "object") {
    return (
      <pre className="overflow-auto whitespace-pre-wrap">
        {JSON.stringify(value, null, 2)}
      </pre>
    );
  }

  return <p className="whitespace-pre-wrap">{String(value)}</p>;
}

const reportViews = [
  { id: "overview", label: "Overview", fields: ["Probable Root Cause", "Confidence Assessment", "Incident Summary", "Analysis Source", "Business Impact", "Escalation Reason", "Assigned Team", "Validation Errors"] },
  { id: "actions", label: "Actions", fields: ["Recommended Actions", "Diagnostic Steps"] },
  { id: "evidence", label: "Evidence", fields: ["Supporting Claims", "Missing Evidence", "Evidence References", "Knowledge Base References"] }
];

function InvestigationReport({ fields, observedEvidence, retrievedEvidence, result }) {
  const [selected, setSelected] = useState("overview");
  const view = reportViews.find(item => item.id === selected);
  const values = new Map(fields);
  const visible = view.fields.filter(label => values.has(label));
  const lists = [
    ["Incident evidence", observedEvidence],
    ["Retrieved knowledge", retrievedEvidence]
  ];

  return (
    <div>
      <div className="investigation-view-switch" role="group" aria-label="Report views">
        {reportViews.map(item => (
          <button type="button" key={item.id} aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}>
            {item.label}
          </button>
        ))}
      </div>
      <div className={`investigation-report-content investigation-report-content--${selected}`}>
        {visible.map(label => {
          const value = values.get(label);
          const confidence = label === "Confidence Assessment";
          return (
            <section key={label} className={`investigation-finding${confidence ? " investigation-finding--confidence" : ""}`}>
              <h4>{label}</h4>
              {confidence && typeof value === "number" && value >= 0 && value <= 1 ? (
                <strong>{new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 }).format(value)}</strong>
              ) : <ReportValue value={value} />}
            </section>
          );
        })}
        {selected !== "evidence" && visible.length === 0 && (
          <p className="investigation-muted">No {selected === "actions" ? "actions" : "summary findings"} recorded for this run.</p>
        )}
      </div>
      {selected === "evidence" && (
        <div className="investigation-evidence">
          {lists.map(([title, evidence]) => Array.isArray(evidence) && evidence.length > 0 && (
            <CompactEvidence key={title} title={title} evidence={evidence} />
          ))}
          <details className="incident-disclosure incident-report-section">
            <summary>Raw investigation response <ChevronDown size={15} aria-hidden="true" /></summary>
            <pre className="incident-log incident-log--full" tabIndex={0} aria-label="Raw investigation response">
              {JSON.stringify(result, null, 2)}
            </pre>
          </details>
        </div>
      )}
    </div>
  );
}

export default function RCAReport({ result, compact = false, workspace = false }) {
  if (!result || (Array.isArray(result) && result.length === 0)) {
    return <p>No investigation report available.</p>;
  }

  if (Array.isArray(result)) {
    if (compact) return <ReportArchive reports={result} />;
    return (
      <div className="space-y-5">
        {result.map((item, index) => (
          <RCAReport
            key={item.investigation_id || index}
            result={item}
          />
        ))}
      </div>
    );
  }

  const report = getReport(result);
  const analysis = getAnalysis(report);
  const observedEvidence = report.evidence ?? result.evidence;
  const retrievedEvidence =
    report.retrieved_knowledge ??
    report.retrieved_evidence ??
    report.retrieved_documents ??
    result.retrieved_knowledge ??
    result.retrieved_evidence ??
    result.retrieved_documents;

  const supportingClaims = analysis.supporting_claims?.map(claim => {
    const references = claim.evidence_ids?.join(", ");
    return references ? `${claim.claim} (${references})` : claim.claim;
  });

  const fields = [
    ["Incident Summary", report.incident_summary ?? report.summary ?? report.message],
    ["Analysis Source", {
      fixture: "Offline synthetic fixture",
      "fixture-fallback": "Offline fixture fallback",
      "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
      ollama: "Local Ollama"
    }[report.analysis_provider]],
    ["Probable Root Cause", analysis.probable_root_cause ?? analysis.root_cause],
    ["Business Impact", analysis.business_impact ?? report.business_impact],
    ["Confidence Assessment", analysis.confidence],
    ["Diagnostic Steps", analysis.diagnostic_steps],
    ["Recommended Actions",
      analysis.recommended_resolution ?? analysis.recovery_plan ??
      analysis.recommended_actions ?? analysis.recommendations],
    ["Supporting Claims", supportingClaims],
    ["Evidence References", analysis.evidence_references ?? analysis.evidence_ids],
    ["Knowledge Base References", analysis.knowledge_evidence_ids],
    ["Missing Evidence", analysis.missing_evidence ?? analysis.missing_information],
    ["Escalation Reason", report.escalation_reason ?? report.reason],
    ["Assigned Team", report.assigned_team],
    ["Validation Errors", report.validation_errors]
  ].filter(([, value]) =>
    value != null && value !== "" && (!Array.isArray(value) || value.length > 0)
  );

  if (workspace || compact) {
    return <InvestigationReport fields={fields} observedEvidence={observedEvidence}
      retrievedEvidence={retrievedEvidence} result={result} />;
  }

  return (
    <div className="space-y-5">
      {fields.map(([label, value]) => (
        <section
          key={label}
          className="rounded-lg border border-slate-500/20 p-4"
        >
          <h3 className="mb-3 font-semibold">
            {label}
          </h3>

          <ReportValue value={value} />
        </section>
      ))}

      {Array.isArray(observedEvidence) && observedEvidence.length > 0 && (
        <section>
          <h3 className="mb-3 font-semibold">Incident Evidence</h3>
          <EvidencePanel evidence={observedEvidence} />
        </section>
      )}

      {Array.isArray(retrievedEvidence) && retrievedEvidence.length > 0 && (
        <section>
          <h3 className="mb-3 font-semibold">Retrieved Knowledge</h3>
          <EvidencePanel evidence={retrievedEvidence} />
        </section>
      )}

      <details>
        <summary className="cursor-pointer">
          View raw investigation response
        </summary>

        <pre className="mt-3 max-h-96 overflow-auto
                       whitespace-pre-wrap text-xs">
          {JSON.stringify(result, null, 2)}
        </pre>
      </details>
    </div>
  );
}