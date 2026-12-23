-- Run as a superuser / DB owner on your SOC database.
-- Replace CHANGE_ME_RO and CHANGE_ME_RW before executing.

CREATE TABLE IF NOT EXISTS devices (
    id TEXT PRIMARY KEY,
    hostname TEXT NOT NULL,
    ip_address INET NOT NULL,
    os_family TEXT NOT NULL,
    isolation_status TEXT NOT NULL DEFAULT 'normal',
    last_seen TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(id),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'triaging', 'contained', 'resolved', 'false_positive')),
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    incident_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_severity_created ON alerts (severity, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_devices_ip ON devices (ip_address);
CREATE INDEX IF NOT EXISTS idx_audit_incident_created ON audit_logs (incident_id, created_at DESC);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'soc_mcp_ro') THEN
        CREATE ROLE soc_mcp_ro LOGIN PASSWORD 'CHANGE_ME_RO';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'soc_mcp_rw') THEN
        CREATE ROLE soc_mcp_rw LOGIN PASSWORD 'CHANGE_ME_RW';
    END IF;
END$$;

ALTER ROLE soc_mcp_ro SET default_transaction_read_only = on;
ALTER ROLE soc_mcp_ro SET statement_timeout = '3s';
ALTER ROLE soc_mcp_rw SET statement_timeout = '5s';

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO soc_mcp_ro, soc_mcp_rw', current_database());
END$$;

GRANT USAGE ON SCHEMA public TO soc_mcp_ro, soc_mcp_rw;

-- Read-only role: SELECT only
GRANT SELECT ON TABLE alerts, devices, audit_logs TO soc_mcp_ro;

-- Read-write role: narrow mutations + audit log append
GRANT SELECT ON TABLE alerts, devices, audit_logs TO soc_mcp_rw;
GRANT UPDATE (status, updated_at) ON TABLE alerts TO soc_mcp_rw;
GRANT INSERT (incident_id, actor, action, reason, details) ON TABLE audit_logs TO soc_mcp_rw;
GRANT USAGE, SELECT ON SEQUENCE audit_logs_id_seq TO soc_mcp_rw;

-- Seed sample SOC rows (idempotent for local/CI runs)
INSERT INTO devices (id, hostname, ip_address, os_family, isolation_status)
VALUES ('dev-01', 'web-prod-01', '10.10.4.12/32', 'linux', 'normal')
ON CONFLICT (id) DO NOTHING;

INSERT INTO alerts (id, device_id, severity, status, title)
VALUES ('alt-1001', 'dev-01', 'high', 'open', 'Outbound SSH beacon detected')
ON CONFLICT (id) DO NOTHING;
