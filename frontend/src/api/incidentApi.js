import api from "./client";

export const incidentApi = {
  demoScenarios: signal => api.get("/incidents/demo-scenarios", { signal }),

  list: params =>
    api.get("/dashboard/incidents", { params }),

  stats: () =>
    api.get("/dashboard/stats"),

  create: data =>
    api.post("/incidents", data),

  get: id =>
    api.get(`/incidents/${id}`),

  updateStatus: (id, data) =>
    api.patch(`/incidents/${id}/status`, data),

  remove: id =>
    api.delete(`/incidents/${id}`),

  history: id =>
    api.get(`/incidents/${id}/history`),

  investigations: id =>
    api.get(`/incidents/${id}/investigations`),

  audit: id =>
    api.get(`/incidents/${id}/audit`)
};