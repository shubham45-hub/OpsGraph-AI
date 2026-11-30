import { useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { authApi } from "../api/authApi";
import { getErrorMessage } from "../api/client";
import { useAuth } from "../context/sessionContext";

export default function AuthPages({ registering = false }) {
  const { expired, signIn } = useAuth();
  const { state } = useLocation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [registered, setRegistered] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const body = { email: values.get("email"), password: values.get("password") };
    setBusy(true);
    setError("");
    try {
      if (registering) {
        await authApi.register(body);
        setRegistered(true);
      } else {
        await signIn(body);
      }
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      form.elements.password.value = "";
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-md content-center px-4 py-8">
      <section className="panel space-y-5" aria-labelledby="auth-heading">
        <header>
          <p className="text-sm font-semibold text-blue-700 dark:text-blue-300">OpsGraph AI</p>
          <h1 id="auth-heading" className="mt-1 text-2xl font-bold">
            {registering ? "Request an account" : "Sign in"}
          </h1>
        </header>

        {expired && !registering && <p role="status">Your session expired. Sign in to continue.</p>}
        {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}

        {registered ? (
          <p role="status">Request received. An administrator must activate new accounts.</p>
        ) : (
          <form className="space-y-4" onSubmit={submit}>
            <label className="block space-y-1 text-sm">
              <span>Email address</span>
              <input className="field" name="email" type="email" autoComplete="username"
                maxLength={254} required />
            </label>
            <div className="space-y-1">
              <label className="block space-y-1 text-sm">
                <span>Password</span>
                <input className="field" name="password" type="password"
                  autoComplete={registering ? "new-password" : "current-password"}
                  minLength={registering ? 8 : 1} maxLength={128}
                  aria-describedby={registering ? "password-rules" : undefined} required />
              </label>
              {registering && <small id="password-rules">Use at least 8 characters.</small>}
            </div>
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? "Submitting…" : registering ? "Send request" : "Sign in"}
            </button>
          </form>
        )}

        <Link className="text-sm text-blue-700 underline dark:text-blue-300"
          to={registering ? "/login" : "/register"} state={state}>
          {registering ? "Back to sign in" : "Request an account"}
        </Link>
      </section>
    </main>
  );
}
