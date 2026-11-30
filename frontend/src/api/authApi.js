import api from "./client";

export const authApi = {
  session: () => api.get("/auth/me", { skipSessionSignal: true }),
  activity: () => api.post("/auth/activity", null, { skipSessionSignal: true }),
  login: body => api.post("/auth/login", body, { skipSessionSignal: true }),
  register: body => api.post("/auth/register", body, { skipSessionSignal: true }),
  logout: () => api.post("/auth/logout", null, { skipSessionSignal: true }),
  users: (params, signal) => api.get("/auth/users", { params, signal }),
  updateUser: (id, body) => api.patch(`/auth/users/${encodeURIComponent(id)}`, body),
  audit: (params, signal) => api.get("/auth/audit", { params, signal })
};
