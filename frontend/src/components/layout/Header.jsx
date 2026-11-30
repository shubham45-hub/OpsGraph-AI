import { Moon, Sun, RefreshCw } from "lucide-react";
import { useState } from "react";

import { getErrorMessage } from "../../api/client";
import { useAuth } from "../../context/sessionContext";

import { useTheme } from "../../context/ThemeContext";

export default function Header() {
  const { theme, toggleTheme } = useTheme();
  const { user, signOut } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function logout() {
    setBusy(true);
    setError("");
    try {
      await signOut();
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <header className="flex items-center justify-between
      border-b border-slate-200 bg-white px-5 py-4
      dark:border-slate-800 dark:bg-slate-900">

      <div>
        <h1 className="font-semibold">
          Production Support Console
        </h1>

        <p className="text-xs text-slate-500">
          Local development environment
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3">
        <span className="text-sm" title={user.email}>{user.role}</span>
        <button type="button" className="btn-secondary" onClick={logout} disabled={busy}>
          {busy ? "Signing out…" : "Sign out"}
        </button>
        {error && <span role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</span>}
        <button
          className="btn-secondary"
          title="Reload application"
          aria-label="Reload application"
          onClick={() => window.location.reload()}
        >
          <RefreshCw size={18} />
        </button>

        <button
          className="btn-secondary"
          title="Change theme"
          aria-label="Change theme"
          onClick={toggleTheme}
        >
          {theme === "dark"
            ? <Sun size={18} />
            : <Moon size={18} />}
        </button>
      </div>
    </header>
  );
}