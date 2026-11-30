import { createContext, useContext } from "react";

export const SessionContext = createContext(null);

export const permissions = Object.freeze({
  create: "incident:create",
  update: "incident:update",
  remove: "incident:delete",
  investigate: "investigation:start",
  propose: "remediation:propose",
  review: "remediation:review",
  knowledge: "knowledge:manage",
  users: "security:users",
  audit: "security:audit"
});

export function useAuth() {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useAuth requires AuthProvider.");
  return context;
}
