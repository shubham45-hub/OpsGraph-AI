import { AlertCircle } from "lucide-react";

export default function ErrorMessage({
  message,
  retry
}) {
  if (!message) return null;

  return (
    <div role="alert"
      className="rounded-lg border border-red-500/30
                 bg-red-500/10 p-4 text-red-500">

      <div className="flex items-center gap-2">
        <AlertCircle size={20} />

        <span>{message}</span>
      </div>

      {retry && (
        <button
          className="mt-3 underline"
          onClick={retry}
        >
          Try again
        </button>
      )}
    </div>
  );
}