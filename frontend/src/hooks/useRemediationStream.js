import { useEffect, useState } from "react";
import { getErrorMessage } from "../api/client";
import { remediationApi } from "../api/remediationApi";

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

    async function refresh() {
      const requestNumber = ++refreshCount;
      try {
        const { data } = await remediationApi.get(runId, controller.signal);
        if (requestNumber === refreshCount && !controller.signal.aborted) {
          setRun(data);
          setError("");
        }
        return true;
      } catch (error) {
        if (requestNumber === refreshCount && !controller.signal.aborted) {
          setError(getErrorMessage(error));
        }
        return false;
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
      setEvents(previous => previous.some(event => event.event_id === item.event_id)
        ? previous
        : [...previous, item]);
      if (["workflow_running", "approval_requested", "decision_recorded",
        "workflow_finished"].includes(item.event_type)) {
        void refresh();
      }
    }

    async function connect() {
      if (!(await refresh()) || controller.signal.aborted) return;
      source = new EventSource(remediationApi.eventUrl(runId));
      for (const type of Object.keys(eventLabels)) source.addEventListener(type, receive);
      source.onopen = () => {
        setConnection("Live");
        void refresh();
      };
      source.onerror = async () => {
        setConnection("Reconnecting");
        if (!(await refresh()) && !controller.signal.aborted) {
          source.close();
          setConnection("Disconnected");
        }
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
    return () => {
      controller.abort();
      source?.close();
    };
  }, [runId, reload]);

  return { run, events, error, connection, refresh: () => setReload(value => value + 1) };
}
