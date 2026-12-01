import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../../context/sessionContext";

export default function ProtectedRoute({ permission, guestOnly = false }) {
  const { status, can, refresh } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return <main className="p-6" role="status">Checking your session…</main>;
  }
  if (status === "error") {
    return (
      <main className="space-y-3 p-6">
        <p role="alert">The service may be waking up. Wait a moment and try again.</p>
        <button type="button" className="btn-secondary" onClick={refresh}>Try again</button>
      </main>
    );
  }
  if (guestOnly) {
    const requested = location.state?.returnTo;
    const isInternal = typeof requested === "string" && /^\/(?![\\/])/.test(requested);
    return status === "ready" ? <Navigate to={isInternal ? requested : "/"} replace /> : <Outlet />;
  }
  if (status !== "ready") {
    return <Navigate to="/login" replace state={{ returnTo: location.pathname + location.search }} />;
  }
  if (permission && !can(permission)) {
    return <p className="panel" role="alert">Your role does not permit access to this page.</p>;
  }
  return <Outlet />;
}
