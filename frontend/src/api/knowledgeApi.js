import api from "./client";

export const knowledgeApi = {
  stats: () =>
    api.get("/knowledge/stats"),

  ingest: () =>
    api.post("/knowledge/ingest"),

  ingestHistory: () =>
    api.post("/knowledge/ingest-history"),

  search: data =>
    api.post("/knowledge/search", data)
};