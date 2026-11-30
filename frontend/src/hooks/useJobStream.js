import {
  useEffect,
  useState
} from "react";

import { jobApi } from "../api/jobApi";
import { getErrorMessage } from "../api/client";

const terminalStatuses = new Set([
  "SUCCEEDED",
  "FAILED",
  "INTERRUPTED"
]);

const eventTypes = [
  "job_queued",
  "job_started",
  "node_completed",
  "job_finished",
  "job_interrupted"
];

export function useJobStream(jobId) {
  const [job, setJob] = useState(null);
  const [events, setEvents] = useState([]);
  const [connection, setConnection] = useState("connecting");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let source = null;
    let retryTimer = null;

    const seen = new Set();

    async function refreshJob() {
      try {
        const response = await jobApi.get(jobId);

        if (!active) return;

        setJob(response.data);
        setError("");

        return response.data;
      } catch (error) {
        if (active) {
          setError(getErrorMessage(error));
        }
      }
    }

    function stopStream() {
      source?.close();

      if (retryTimer !== null) {
        clearTimeout(retryTimer);
        retryTimer = null;
      }

      if (active) {
        setConnection("closed");
      }
    }

    async function handleEvent(message) {
      if (!active) return;

      try {
        const event = JSON.parse(message.data);

        if (seen.has(event.event_id)) return;

        seen.add(event.event_id);

        setEvents(previous => [
          ...previous,
          event
        ]);

        setJob(previous => {
          if (!previous) return previous;

          return {
            ...previous,

            progress: Math.max(
              previous.progress || 0,
              event.payload?.progress || 0
            )
          };
        });

        if (
          event.event_type === "job_finished" ||
          event.event_type === "job_interrupted"
        ) {
          stopStream();

          await refreshJob();
        } else if (
          event.event_type === "job_started"
        ) {
          await refreshJob();
        }
      } catch {
        setError("Unable to process a stream event.");
      }
    }

    async function initialize() {
      const initialJob = await refreshJob();

      if (!active) return;

      if (!initialJob) {
        setConnection("closed");
        return;
      }

      source = new EventSource(
        `/api/jobs/${encodeURIComponent(jobId)}/events`
      );

      eventTypes.forEach(type => {
        source.addEventListener(type, handleEvent);
      });

      source.addEventListener("session_closed", () => {
        stopStream();
        void refreshJob();
      });

      source.onopen = () => {
        if (!active) return;

        setConnection("connected");

        clearTimeout(retryTimer);
        retryTimer = null;
      };

      source.onerror = () => {
        if (!active) return;

        setConnection("reconnecting");

        if (retryTimer !== null) return;

        retryTimer = setTimeout(async () => {
          retryTimer = null;

          const current = await refreshJob();

          if (!active) return;

          if (!current || terminalStatuses.has(current.status)) {
            stopStream();
          }
        }, 2000);
      };
    }

    if (jobId) initialize();

    return () => {
      active = false;
      source?.close();
      clearTimeout(retryTimer);
    };
  }, [jobId]);

  return {
    job,
    events,
    connection,
    error
  };
}