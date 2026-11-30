
CREATE TABLE IF NOT EXISTS incidents (
    incident_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL UNIQUE,
    service_name TEXT NOT NULL,
    logs TEXT NOT NULL,

    priority TEXT NOT NULL DEFAULT 'UNKNOWN'
        CHECK (
            priority IN (
                'UNKNOWN', 'NONE',
                'P1', 'P2', 'P3', 'P4'
            )
        ),

    status TEXT NOT NULL DEFAULT 'NEW'
        CHECK (
            status IN (
                'NEW',
                'INVESTIGATING',
                'AWAITING_REVIEW',
                'ESCALATED',
                'NO_INCIDENT',
                'FAILED',
                'RESOLVED',
                'CLOSED'
            )
        ),

    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);


CREATE TABLE IF NOT EXISTS incident_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    incident_id TEXT NOT NULL,

    old_status TEXT,
    new_status TEXT NOT NULL,

    changed_at TEXT NOT NULL,

    FOREIGN KEY (incident_id)
        REFERENCES incidents(incident_id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS investigations (
    investigation_id TEXT PRIMARY KEY,

    incident_id TEXT NOT NULL,

    report_json TEXT NOT NULL,

    status TEXT NOT NULL,

    created_at TEXT NOT NULL,

    FOREIGN KEY (incident_id)
        REFERENCES incidents(incident_id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    incident_id TEXT NOT NULL,

    action TEXT NOT NULL,

    details TEXT NOT NULL,

    created_at TEXT NOT NULL
);


CREATE INDEX IF NOT EXISTS idx_incident_status
ON incidents(status);


CREATE INDEX IF NOT EXISTS idx_incident_priority
ON incidents(priority);


CREATE INDEX IF NOT EXISTS idx_history_incident
ON incident_history(incident_id);


CREATE INDEX IF NOT EXISTS idx_investigation_incident
ON investigations(incident_id);


CREATE INDEX IF NOT EXISTS idx_audit_incident
ON audit_logs(incident_id);
