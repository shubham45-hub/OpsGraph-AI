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
  "job_resumed",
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
    let cursor = 0;
    let lastEvent = 0;
    let polling = false;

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
        cursor = Math.max(cursor, event.event_id);
        lastEvent = Date.now();

        setEvents(previous => [
          ...previous,
          event
        ].sort((left, right) => left.event_id - right.event_id));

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
          ["job_started", "job_resumed"].includes(event.event_type)
        ) {
          await refreshJob();
        }
      } catch {
        setError("Unable to process a stream event.");
      }
    }

    async function recoverTimeline() {
      if (!active || polling || Date.now() - lastEvent < 6000) return;
      polling = true;
      try {
        const current = await refreshJob();
        const { data } = await jobApi.timeline(jobId, cursor);
        for (const item of data) await handleEvent({ data: JSON.stringify(item) });
        if (active && terminalStatuses.has(current?.status) && data.length < 100) stopStream();
      } catch {
        // EventSource keeps reconnecting while the REST fallback is unavailable.
      } finally {
        polling = false;
      }
    }

    async function initialize() {
      const initialJob = await refreshJob();

      if (!active) return;

      if (!initialJob) {
        setConnection("reconnecting");
      }

      source = new EventSource(
        `/api/jobs/${encodeURIComponent(jobId)}/events`
      );

      eventTypes.forEach(type => {
        source.addEventListener(type, handleEvent);
      });

      source.addEventListener("stream_end", () => { stopStream(); void refreshJob(); });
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

        retryTimer = setTimeout(() => {
          retryTimer = null;
          void recoverTimeline();
        }, 2000);
      };
    }

    if (jobId) void initialize();
    const watchdog = setInterval(() => {
      if (source?.readyState !== EventSource.CLOSED) void recoverTimeline();
    }, 6000);

    return () => {
      active = false;
      source?.close();
      clearTimeout(retryTimer);
      clearInterval(watchdog);
    };
  }, [jobId]);

  return {
    job,
    events,
    connection,
    error
  };
}