import { useEffect, useState } from "react";
import { getErrorMessage } from "../api/client";
import { remediationApi } from "../api/remediationApi";

const terminal = new Set(["RECOVERED", "REJECTED", "ROLLED_BACK", "ROLLBACK_FAILED", "FAILED"]);

export const eventLabels = {
  workflow_queued: "Workflow queued",
  workflow_running: "Workflow running",
  plan_proposed: "Plan proposed",
  risk_assessed: "Risk assessed",
  approval_requested: "Approval requested",
  decision_recorded: "Decision recorded",
  simulation_started: "Simulation started",
  action_applied: "Simulated action applied",
  action_failed: "Simulated action failed",
  recovery_checked: "Recovery checked",
  rollback_checked: "Rollback checked",
  escalation_required: "Manual escalation required",
  workflow_finished: "Workflow finished"
};

export function useRemediationStream(runId) {
  const [run, setRun] = useState(null);
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");
  const [connection, setConnection] = useState("Connecting");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let source;
    let refreshCount = 0;
    let cursor = 0;
    let lastEvent = 0;
    let polling = false;

    async function refresh() {
      const requestNumber = ++refreshCount;
      try {
        const { data } = await remediationApi.get(runId, controller.signal);
        if (requestNumber === refreshCount && !controller.signal.aborted) {
          setRun(data);
          setError("");
        }
        return data;
      } catch (error) {
        if (requestNumber === refreshCount && !controller.signal.aborted) {
          setError(getErrorMessage(error));
        }
        return null;
      }
    }

    function receive(message) {
      let item;
      try {
        item = JSON.parse(message.data);
      } catch {
        setError("The server sent an unreadable timeline event.");
        return;
      }
      cursor = Math.max(cursor, item.event_id);
      lastEvent = Date.now();
      setEvents(previous => previous.some(event => event.event_id === item.event_id)
        ? previous
        : [...previous, item].sort((left, right) => left.event_id - right.event_id));
      if (["workflow_running", "approval_requested", "decision_recorded",
        "workflow_finished"].includes(item.event_type)) {
        void refresh();
      }
    }

    async function recoverTimeline() {
      if (polling || controller.signal.aborted || source?.readyState === EventSource.CLOSED ||
          Date.now() - lastEvent < 6000) return;
      polling = true;
      try {
        const current = await refresh();
        if (controller.signal.aborted) return;
        const { data } = await remediationApi.timeline(runId, cursor, controller.signal);
        if (controller.signal.aborted) return;
        data.forEach(item => receive({ data: JSON.stringify(item) }));
        if (terminal.has(current?.status) && data.length < 100) {
          source?.close();
          setConnection("Complete");
        }
      } catch {
        // The browser retries the stream while the timeline API is unavailable.
      } finally {
        polling = false;
      }
    }

    async function connect() {
      const current = await refresh();
      if (controller.signal.aborted) return;
      if (!current) setConnection("Reconnecting");
      source = new EventSource(remediationApi.eventUrl(runId));
      for (const type of Object.keys(eventLabels)) source.addEventListener(type, receive);
      source.onopen = () => {
        setConnection("Live");
        void refresh();
      };
      source.onerror = () => {
        setConnection("Reconnecting");
        void recoverTimeline();
      };
      source.addEventListener("session_closed", () => {
        source.close();
        setConnection("Disconnected");
        void refresh();
      });
      source.addEventListener("stream_end", () => {
        source.close();
        setConnection("Complete");
        void refresh();
      });
    }

    void connect();
    const watchdog = setInterval(recoverTimeline, 6000);
    return () => {
      clearInterval(watchdog);
      controller.abort();
      source?.close();
    };
  }, [runId, reload]);

  return { run, events, error, connection, refresh: () => setReload(value => value + 1) };
}
