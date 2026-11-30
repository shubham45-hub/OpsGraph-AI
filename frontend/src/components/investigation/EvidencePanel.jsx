import { FileText } from "lucide-react";

const evidenceSourceLabels = {
  log: "Application log",
  monitoring: "Monitoring"
};

export default function EvidencePanel({
  evidence = []
}) {
  const items = Array.isArray(evidence)
    ? evidence
    : [];

  if (items.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No retrieved evidence available.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {items.map((item, index) => (
        <article
          key={`${item.evidence_id || item.chunk_id || item.id || "evidence"}-${index}`}
          className="rounded-lg border border-slate-500/20 p-4"
        >
          <div className="flex items-center gap-2">
            <FileText size={18} className="text-blue-500" />

            <h4 className="font-semibold">
              {item.title ||
                item.evidence_id ||
                item.source ||
                item.source_name ||
                `Evidence ${index + 1}`}
            </h4>
          </div>

          <p className="mt-2 text-xs text-slate-500">
            {item.source_type || evidenceSourceLabels[item.source] || "Evidence"}
          </p>

          {typeof item.score === "number" && (
            <p className="text-sm text-blue-500">
              Retrieval score: {item.score.toFixed(3)}
            </p>
          )}

          <p className="mt-3 whitespace-pre-wrap text-sm">
            {item.text ||
              item.content ||
              item.snippet ||
              item.description ||
              JSON.stringify(item, null, 2)}
          </p>
        </article>
      ))}
    </div>
  );
}