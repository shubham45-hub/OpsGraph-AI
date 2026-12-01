import api from "./client";

export const remediationApi = {
  start: (jobId, scenario) =>
    api.post("/remediations", { job_id: jobId, scenario }),
  list: (params, signal) =>
    api.get("/remediations", { params, signal }),
  get: (runId, signal) =>
    api.get(`/remediations/${encodeURIComponent(runId)}`, { signal }),
  timeline: (runId, afterId, signal) =>
    api.get(`/remediations/${encodeURIComponent(runId)}/audit`, { params: { after_id: afterId }, signal }),
  decide: (runId, decision) =>
    api.post(`/remediations/${encodeURIComponent(runId)}/decisions`, decision),
  eventUrl: runId => `/api/remediations/${encodeURIComponent(runId)}/events`
};

export const scenarios = {
  recoverable: "Recovery exercise",
  verification_failure: "Verification failure exercise",
  action_failure: "Action failure exercise"
};
