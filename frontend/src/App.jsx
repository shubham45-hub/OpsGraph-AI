import {
  BrowserRouter,
  Routes,
  Route
} from "react-router-dom";

import Layout from "./components/layout/Layout";

import Dashboard from "./pages/Dashboard";
import Incidents from "./pages/Incidents";
import CreateIncident from "./pages/CreateIncident";
import IncidentDetails from "./pages/IncidentDetails";
import Investigation from "./pages/Investigation";
import ActiveInvestigations from "./pages/ActiveInvestigations";
import KnowledgeBase from "./pages/KnowledgeBase";
import RemediationDashboard from "./pages/RemediationDashboard";
import RemediationDetails from "./pages/RemediationDetails";
import NotFound from "./pages/NotFound";
import AuthPages from "./pages/AuthPages";
import Security from "./pages/Security";
import Observability from "./pages/Observability";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import { permissions } from "./context/sessionContext";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<ProtectedRoute guestOnly />}>
          <Route path="login" element={<AuthPages key="login" />} />
          <Route path="register" element={<AuthPages key="register" registering />} />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="incidents/:id" element={<IncidentDetails />} />
            <Route path="investigations" element={<ActiveInvestigations />} />
            <Route path="investigations/:jobId" element={<Investigation />} />
            <Route path="knowledge" element={<KnowledgeBase />} />
            <Route path="remediations" element={<RemediationDashboard />} />
            <Route path="remediations/:runId" element={<RemediationDetails />} />

            <Route element={<ProtectedRoute permission={permissions.create} />}>
              <Route path="incidents/new" element={<CreateIncident />} />
            </Route>
            <Route element={<ProtectedRoute permission={permissions.users} />}>
              <Route path="security" element={<Security />} />
              <Route path="observability" element={<Observability />} />
            </Route>

            <Route path="*" element={<NotFound />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
