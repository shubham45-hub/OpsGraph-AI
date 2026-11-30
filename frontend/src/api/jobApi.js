import api from "./client";

export const jobApi = {
  active: params => api.get("/jobs/active", { params }),

  create: incidentId =>
    api.post("/jobs", {
      incident_id: incidentId
    }),

  get: jobId =>
    api.get(`/jobs/${jobId}`),

  timeline: (jobId, afterId = 0) =>
    api.get(`/jobs/${jobId}/timeline`, {
      params: {
        after_id: afterId
      }
    }),

  retry: jobId =>
    api.post(`/jobs/${jobId}/retry`)
};