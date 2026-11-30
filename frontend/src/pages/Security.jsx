import { useCallback, useState } from "react";
import { ChevronDown, ChevronLeft, ChevronRight, Clock3, KeyRound, LockKeyhole, RefreshCw, ShieldCheck, UsersRound } from "lucide-react";

import { authApi } from "../api/authApi";
import { getErrorMessage } from "../api/client";
import ErrorMessage from "../components/common/ErrorMessage";
import { useAuth } from "../context/sessionContext";
import { useApi } from "../hooks/useApi";
import "./Security.css";

const accountPageSize = 12;
const activityPageSize = 8;
const roles = {
  ADMIN: { label: "Administrator", access: "Manages accounts, security activity, and all operations." },
  VIEWER: { label: "Viewer", access: "Can read incidents and investigations." },
  L1: { label: "L1 engineer", access: "Can manage incidents, run investigations, and propose remediation." },
  L2: { label: "L2 engineer", access: "Can review remediation and manage the knowledge base." }
};
const events = {
  admin_bootstrapped: "Administrator created",
  registration_pending: "Account requested",
  registration_received: "Registration request received",
  login_succeeded: "Signed in",
  login_failed: "Sign-in rejected",
  session_revoked: "Session ended",
  session_denied: "Session rejected",
  permission_denied: "Action blocked",
  account_updated: "Account access changed"
};
const blockedEvents = new Set(["login_failed", "session_denied", "permission_denied"]);
const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function readable(value) {
  return value.replaceAll("_", " ");
}

function AccountRow({ account, onSaved }) {
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isAdmin = account.role === "ADMIN";

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await authApi.updateUser(account.id, draft);
      setDraft(null);
      onSaved(data);
    } catch (error) {
      setError(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="security-account">
      <div className="security-account-main">
        <span className={`security-account-icon${isAdmin ? " security-account-icon--admin" : ""}`} aria-hidden="true">
          {isAdmin ? <ShieldCheck size={18} /> : account.email.slice(0, 1).toUpperCase()}
        </span>
        <div className="security-identity">
          <strong>{account.email}</strong>
          <div className="security-pills">
            <span className="security-role">{roles[account.role]?.label ?? account.role}</span>
            <span className={`security-state security-state--${account.enabled ? "active" : "inactive"}`}>
              {account.enabled ? "Active" : "Inactive"}
            </span>
          </div>
        </div>
        {isAdmin ? (
          <span className="security-protected"><LockKeyhole size={13} aria-hidden="true" /> Protected</span>
        ) : (
          <button type="button" className="security-button" aria-expanded={Boolean(draft)}
            aria-label={`Edit access for ${account.email}`} disabled={busy}
            onClick={() => {
              setError("");
              setDraft(draft ? null : { role: account.role, enabled: account.enabled });
            }}>
            Edit access
          </button>
        )}
      </div>

      {draft && (
        <form className="security-editor" onSubmit={save} aria-label={`Account access for ${account.email}`}>
          <div className="security-editor-fields">
            <label className="security-field">
              <span>Role</span>
              <select name="role" className="field" value={draft.role} disabled={busy}
                onChange={event => setDraft({ ...draft, role: event.target.value })}>
                {["VIEWER", "L1", "L2"].map(role => <option key={role} value={role}>{roles[role].label}</option>)}
              </select>
              <small>{roles[draft.role]?.access}</small>
            </label>
            <label className="security-field">
              <span>Account status</span>
              <select name="status" className="field" value={draft.enabled ? "active" : "inactive"} disabled={busy}
                onChange={event => setDraft({ ...draft, enabled: event.target.value === "active" })}>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
              <small>{draft.enabled ? "Verify the requester before activating access." : "This account cannot sign in."}</small>
            </label>
          </div>
          <ErrorMessage message={error} />
          <div className="security-editor-actions">
            <button type="button" className="security-button" disabled={busy} onClick={() => setDraft(null)}>Cancel</button>
            <button type="submit" className="security-button security-button--primary"
              disabled={busy || (draft.role === account.role && draft.enabled === account.enabled)}>
              {busy ? "Saving…" : "Save changes"}
            </button>
          </div>
        </form>
      )}
    </li>
  );
}

function Pager({ newer, older, onNewer, onOlder, previousLabel, nextLabel, summary }) {
  if (!newer && !older) return null;

  return (
    <div className="security-pagination">
      <span>{summary}</span>
      <div>
        <button type="button" className="security-button" disabled={!newer} onClick={onNewer}>
          <ChevronLeft size={15} aria-hidden="true" /> {previousLabel}
        </button>
        <button type="button" className="security-button" disabled={!older} onClick={onOlder}>
          {nextLabel} <ChevronRight size={15} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

function AuditRow({ row, names }) {
  const actor = row.actor_id && (names.get(row.actor_id) ?? `Account ${row.actor_id.slice(0, 8)}`);
  const target = row.target_id && (names.get(row.target_id) ?? `Account ${row.target_id.slice(0, 8)}`);
  const [role, state] = row.event === "account_updated" ? (row.action ?? "").split(":") : [];
  const action = role && state ? `${roles[role]?.label ?? role} · ${state === "enabled" ? "Active" : "Inactive"}` : row.action;
  const date = new Date(row.at * 1000);
  const blocked = blockedEvents.has(row.event);

  return (
    <li>
      <details className="security-audit-event">
        <summary>
          <span className={`security-event-icon${blocked ? " security-event-icon--blocked" : ""}`} aria-hidden="true">
            {blocked ? <LockKeyhole size={16} /> : <KeyRound size={16} />}
          </span>
          <span className="security-event-info">
            <strong>{events[row.event] ?? readable(row.event)}</strong>
            {(actor || target) && (
              <span>{actor}{actor && target && " → "}{target}</span>
            )}
          </span>
          <time dateTime={date.toISOString()}>{dateTime.format(date)}</time>
          <ChevronDown size={15} className="security-event-chevron" aria-hidden="true" />
        </summary>
        <dl className="security-event-details">
          <div><dt>Event ID</dt><dd>{row.id}</dd></div>
          {row.actor_id && <div><dt>Actor ID</dt><dd>{row.actor_id}</dd></div>}
          {row.target_id && <div><dt>Target ID</dt><dd>{row.target_id}</dd></div>}
          {action && <div><dt>Action</dt><dd>{action}</dd></div>}
        </dl>
      </details>
    </li>
  );
}

export default function Security() {
  const { user } = useAuth();
  const [view, setView] = useState("accounts");
  const [offset, setOffset] = useState(0);
  const [cursors, setCursors] = useState([null]);
  const [notice, setNotice] = useState("");

  const beforeId = cursors.at(-1);
  const fetchAccounts = useCallback(() => authApi.users({ limit: accountPageSize + 1, offset }), [offset]);
  const fetchActivity = useCallback(() => authApi.audit({ limit: activityPageSize + 1, before_id: beforeId }), [beforeId]);
  const accounts = useApi(fetchAccounts);
  const activity = useApi(fetchActivity);
  const accountRows = accounts.data?.slice(0, accountPageSize) ?? [];
  const auditRows = activity.data?.slice(0, activityPageSize) ?? [];
  const names = new Map((accounts.data ?? []).map(account => [account.id, account.email]));
  if (user) names.set(user.id, user.email);
  const showingAccounts = view === "accounts";
  const current = showingAccounts ? accounts : activity;

  function saved(account) {
    setNotice(`Access updated for ${account.email}.`);
    accounts.reload();
    if (beforeId === null) activity.reload();
    else setCursors([null]);
  }

  return (
    <div className="security-workspace">
      <header className="security-hero">
        <div>
          <h2>Accounts and security</h2>
          <p>Manage who can sign in and review recent security activity.</p>
        </div>
        <button type="button" className="security-button security-refresh" onClick={current.reload} disabled={current.loading}>
          <RefreshCw size={15} aria-hidden="true" /> Refresh
        </button>
      </header>

      <div className="security-view-switch" role="group" aria-label="Security view">
        <button type="button" aria-pressed={showingAccounts} onClick={() => setView("accounts")}>
          <UsersRound size={17} aria-hidden="true" /> Accounts
        </button>
        <button type="button" aria-pressed={!showingAccounts} onClick={() => setView("activity")}>
          <Clock3 size={17} aria-hidden="true" /> Audit log
        </button>
      </div>

      {showingAccounts ? (
        <section className="security-panel" aria-labelledby="security-accounts">
          <div className="security-panel-heading">
            <h3 id="security-accounts">Account access</h3>
            <p>Choose a role or activate an account from Edit access.</p>
          </div>
          {notice && <p className="security-notice" role="status">{notice}</p>}
          <ErrorMessage message={accounts.error} retry={accounts.reload} />
          {accounts.loading ? <p className="security-empty" role="status">Loading accounts…</p> : !accounts.error && (
            accountRows.length ? (
              <>
                <ul className="security-accounts">{accountRows.map(account => (
                  <AccountRow key={account.id} account={account} onSaved={saved} />
                ))}</ul>
                <Pager newer={offset > 0} older={accounts.data.length > accountPageSize}
                  onNewer={() => setOffset(value => Math.max(0, value - accountPageSize))}
                  onOlder={() => setOffset(value => value + accountPageSize)}
                  previousLabel="Previous" nextLabel="Next" summary={`Accounts ${offset + 1}–${offset + accountRows.length}`} />
              </>
            ) : <p className="security-empty">No accounts on this page.</p>
          )}
        </section>
      ) : (
        <section className="security-panel" aria-labelledby="security-activity">
          <div className="security-panel-heading">
            <h3 id="security-activity">Security activity</h3>
            <p>Sign-ins, account changes, and blocked actions. Expand an event to see its details.</p>
          </div>
          <ErrorMessage message={activity.error} retry={activity.reload} />
          {activity.loading ? <p className="security-empty" role="status">Loading activity…</p> : !activity.error && (
            auditRows.length ? (
              <>
                <ul className="security-audit">{auditRows.map(row => <AuditRow key={row.id} row={row} names={names} />)}</ul>
                <Pager newer={cursors.length > 1} older={activity.data.length > activityPageSize}
                  onNewer={() => setCursors(values => values.slice(0, -1))}
                  onOlder={() => setCursors(values => [...values, auditRows.at(-1).id])}
                  previousLabel="Newer" nextLabel="Older" summary={`Page ${cursors.length}`} />
              </>
            ) : <p className="security-empty">No security events recorded.</p>
          )}
        </section>
      )}
    </div>
  );
}
