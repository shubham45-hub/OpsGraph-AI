import axios from "axios";

const configuredBaseURL =
  import.meta.env.VITE_API_BASE_URL ||
  "";
const normalizedBaseURL = configuredBaseURL.replace(/\/+$/, "");

const api = axios.create({
  baseURL: normalizedBaseURL.endsWith("/api")
    ? normalizedBaseURL
    : `${normalizedBaseURL}/api`,
  timeout: 85000,

  headers: {
    Accept: "application/json"
  }
});

const sessionObservers = new Set();

export function subscribeToSessionErrors(listener) {
  sessionObservers.add(listener);
  return () => sessionObservers.delete(listener);
}

api.interceptors.response.use(undefined, error => {
  if (!error.config?.skipSessionSignal && [401, 403].includes(error.response?.status)) {
    sessionObservers.forEach(listener => listener());
  }
  return Promise.reject(error);
});

export function getErrorMessage(error) {
  const detail = error.response?.data?.detail;

  if (Array.isArray(detail)) {
    return detail
      .map(item => item.msg)
      .join(", ");
  }

  if (typeof detail === "string") {
    return detail;
  }

  if (error.code === "ECONNABORTED" || [502, 503, 504].includes(error.response?.status)) {
    return "The service may be starting. Wait a moment and try again.";
  }

  return error.message || "Something went wrong.";
}

export default api;