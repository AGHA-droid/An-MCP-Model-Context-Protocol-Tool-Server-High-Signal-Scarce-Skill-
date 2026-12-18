import asyncio
import os
import sys
import uuid

import psycopg
import pytest

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples"))
from mcp_bridge import SocMcpBridge  # noqa: E402


def _bridge() -> SocMcpBridge:
    server_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return SocMcpBridge(
        server_dir=server_dir,
        ro_dsn=os.environ["RO_DSN"],
        rw_dsn=os.environ["RW_DSN"],
    )


def _set_alert_status(alert_id: str, status: str) -> None:
    with psycopg.connect(os.environ["RW_DSN"], autocommit=True) as conn:
        conn.execute(
            "UPDATE alerts SET status = %s, updated_at = NOW() WHERE id = %s",
            (status, alert_id),
        )


def test_ro_role_blocks_writes():
    with psycopg.connect(os.environ["RO_DSN"]) as conn:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            conn.execute("UPDATE alerts SET status = 'open' WHERE id = 'alt-1001'")


def test_atomic_status_update_and_audit_trail():
    incident_id = f"inc-pytest-{uuid.uuid4().hex[:8]}"
    _set_alert_status("alt-1001", "open")

    async def _run():
        bridge = _bridge()
        async with bridge.connect():
            updated = await bridge.call_tool(
                "update_alert_status",
                {
                    "alert_id": "alt-1001",
                    "new_status": "triaging",
                    "actor": "pytest-runner",
                    "incident_id": incident_id,
                    "reason": "Automated guardrail verification",
                },
            )
            assert updated["id"] == "alt-1001"
            assert updated["status"] == "triaging"

            logs = await bridge.call_tool(
                "query_audit_logs",
                {"incident_id": incident_id, "limit": 10},
            )
            entries = logs if isinstance(logs, list) else [logs]
            assert any(
                e["incident_id"] == incident_id and e["action"] == "update_alert_status"
                for e in entries
            )

    try:
        asyncio.run(_run())
    finally:
        _set_alert_status("alt-1001", "open")


def test_invalid_transition_does_not_write_audit_log():
    incident_id = f"inc-invalid-{uuid.uuid4().hex[:8]}"

    async def _run():
        bridge = _bridge()
        async with bridge.connect():
            with pytest.raises(RuntimeError):
                await bridge.call_tool(
                    "update_alert_status",
                    {
                        "alert_id": "alt-1001",
                        "new_status": "not_a_real_status",
                        "actor": "pytest-runner",
                        "incident_id": incident_id,
                        "reason": "Negative transition check",
                    },
                )

            with psycopg.connect(os.environ["RO_DSN"]) as conn:
                count = conn.execute(
                    "SELECT COUNT(*) FROM audit_logs WHERE incident_id = %s",
                    (incident_id,),
                ).fetchone()[0]
                assert count == 0

    asyncio.run(_run())