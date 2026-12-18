# soc-mcp-server (soc-mcp)

Model Context Protocol (MCP) tool server built with Python MCP SDK v2 (`stdio` transport) and PostgreSQL 19 for least-privilege SOC alert triage and audit logging.

## Architecture
- **MCP Server (`src/soc_mcp/server.py`):** Exposes tools and static resources over `stdio` JSON-RPC while keeping `stdout` strictly for protocol frames (logs go to `stderr`).
- **Database Pools (`src/soc_mcp/db.py`):** Splits async `psycopg` pools into read-only (`soc_mcp_ro`) and read-write (`soc_mcp_rw`) with parameterized queries, read-only transaction defaults, and statement timeouts.
- **Schemas & Guardrails (`src/soc_mcp/schemas.py`, `src/soc_mcp/tools/`):** Pydantic v2 input/output validation, structured `ToolError` mapping, and atomic `audit_logs` inserts on mutating calls.

## Tools
- **Read:** `list_alerts`, `get_alert`, `get_device_posture`, `search_devices_by_ip`, `query_audit_logs`
- **Write (audit-by-construction):** `update_alert_status`, `append_audit_entry`

## Environment Variables
- `RO_DSN`: Read-only PostgreSQL DSN (`soc_mcp_ro`)
- `RW_DSN`: Read-write PostgreSQL DSN (`soc_mcp_rw`)

## Companion Client
- [`Incident-Triage-Console`](https://github.com/AGHA-droid/Incident-Triage-Console)
