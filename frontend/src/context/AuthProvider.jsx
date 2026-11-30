import { useCallback, useEffect, useRef, useState } from "react";

import { authApi } from "../api/authApi";
import { subscribeToSessionErrors } from "../api/client";
import { SessionContext } from "./sessionContext";

const guest = { status: "guest", user: null };
const initial = { status: "loading", user: null };

function ready(data) {
  return { ...data, status: "ready", deadline: performance.now() + data.expires_in * 1000 };
}

export default function AuthProvider({ children }) {
  const [session, setSession] = useState(initial);
  const changing = useRef(false);
  const generation = useRef(0);
  const pending = useRef(null);

  const refresh = useCallback(async () => {
    const revision = generation.current;
    if (changing.current || pending.current === revision) return;
    pending.current = revision;
    try {
      const { data } = await authApi.session();
      if (generation.current === revision) setSession(ready(data));
    } catch (error) {
      if (generation.current === revision) {
        if (error.response?.status === 401) {
          setSession(current => ({ ...guest, expired: current.status === "ready" }));
        }
        else setSession(current => current.status === "loading" ? { ...guest, status: "error" } : current);
      }
    } finally {
      if (pending.current === revision) pending.current = null;
    }
  }, []);

  useEffect(() => {
    const checkOnFocus = () => {
      if (!document.hidden) void refresh();
    };
    const unsubscribe = subscribeToSessionErrors(refresh);
    const bootstrap = window.setTimeout(refresh, 0);
    window.addEventListener("focus", checkOnFocus);
    document.addEventListener("visibilitychange", checkOnFocus);
    return () => {
      generation.current += 1;
      window.clearTimeout(bootstrap);
      unsubscribe();
      window.removeEventListener("focus", checkOnFocus);
      document.removeEventListener("visibilitychange", checkOnFocus);
    };
  }, [refresh]);

  useEffect(() => {
    if (session.status !== "ready") return;
    const interval = window.setInterval(refresh, 30_000);
    return () => window.clearInterval(interval);
  }, [refresh, session.status]);

  useEffect(() => {
    if (session.status !== "ready") return;
    const timer = window.setTimeout(refresh, Math.max(0, session.deadline - performance.now()));
    return () => window.clearTimeout(timer);
  }, [refresh, session]);

  useEffect(() => {
    if (session.status !== "ready") return;
    const minimumInterval = 5000;
    const eventTypes = ["pointerdown", "keydown", "wheel"];
    let lastSent = -Infinity;
    let timer;
    let disposed = false;
    let dirty = false;

    function schedule() {
      if (disposed || !dirty || timer !== undefined) return;
      const delay = Math.max(0, minimumInterval - (performance.now() - lastSent));
      timer = window.setTimeout(send, delay);
    }

    async function send() {
      timer = undefined;
      if (disposed) return;
      if (changing.current) {
        timer = window.setTimeout(send, 250);
        return;
      }
      dirty = false;
      lastSent = performance.now();
      changing.current = true;
      const revision = ++generation.current;
      let rejected = false;
      try {
        const { data } = await authApi.activity();
        if (!disposed && generation.current === revision) setSession(ready(data));
      } catch (error) {
        rejected = error.response?.status === 401;
      } finally {
        if (generation.current === revision) {
          changing.current = false;
          if (rejected && !disposed) void refresh();
        }
        schedule();
      }
    }

    function onActivity(event) {
      if (!event.isTrusted || document.hidden) return;
      dirty = true;
      schedule();
    }

    for (const type of eventTypes) window.addEventListener(type, onActivity, { passive: true });
    return () => {
      disposed = true;
      window.clearTimeout(timer);
      for (const type of eventTypes) window.removeEventListener(type, onActivity);
    };
  }, [refresh, session.status]);

  async function signIn(body) {
    changing.current = true;
    generation.current += 1;
    try {
      const { data } = await authApi.login(body);
      setSession(ready(data));
    } finally {
      changing.current = false;
    }
  }

  async function signOut() {
    changing.current = true;
    generation.current += 1;
    try {
      await authApi.logout();
      setSession(guest);
    } finally {
      changing.current = false;
    }
  }

  return (
    <SessionContext.Provider value={{
      ...session, refresh, signIn, signOut,
      can: permission => session.permissions?.includes(permission) ?? false
    }}>
      {children}
    </SessionContext.Provider>
  );
}
