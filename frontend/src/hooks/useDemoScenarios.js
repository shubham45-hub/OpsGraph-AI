import { useEffect, useState } from "react";
import { incidentApi } from "../api/incidentApi";
import { getErrorMessage } from "../api/client";
import { useAuth } from "../context/sessionContext";

export function useDemoScenarios() {
  const { cloud_demo: cloudDemo } = useAuth();
  const [scenarios, setScenarios] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!cloudDemo) return undefined;
    const controller = new AbortController();
    incidentApi.demoScenarios(controller.signal).then(({ data }) => setScenarios(data))
      .catch(error => {
        if (!controller.signal.aborted) setError(getErrorMessage(error));
      });
    return () => controller.abort();
  }, [cloudDemo]);

  return { cloudDemo, scenarios, scenarioError: error };
}
