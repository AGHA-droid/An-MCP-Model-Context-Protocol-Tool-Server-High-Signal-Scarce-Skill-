import asyncio
import logging
import sys
import traceback
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Annotated, Any

from mcp.server import MCPServer
from psycopg_pool import AsyncConnectionPool
from pydantic import Field

from soc_mcp.db import create_db_pools
from soc_mcp.schemas import AlertRecord, AlertStatus, AuditEntry, DevicePosture, Severity, WriteMeta
from soc_mcp.tools.alerts import list_alerts_impl, update_alert_status_impl
from soc_mcp.tools.audit import append_audit_entry_impl, query_audit_logs_impl
from soc_mcp.tools.devices import get_device_posture_impl, search_devices_by_ip_impl

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(level=logging.INFO, stream=sys.stderr)

_ACTIVE_POOLS: ContextVar[dict[str, AsyncConnectionPool] | None] = ContextVar("_ACTIVE_POOLS", default=None)
_LIFESPAN_POOLS: dict[str, AsyncConnectionPool] | None = None


@asynccontextmanager
async def lifespan(server: MCPServer):
    global _LIFESPAN_POOLS
    async with create_db_pools() as pools:
        _LIFESPAN_POOLS = pools
        token = _ACTIVE_POOLS.set(pools)
        try:
            yield pools
        finally:
            _ACTIVE_POOLS.reset(token)
            _LIFESPAN_POOLS = None


mcp = MCPServer("soc-mcp", lifespan=lifespan)


def _pools() -> dict[str, AsyncConnectionPool]:
    pools = _ACTIVE_POOLS.get() or _LIFESPAN_POOLS
    if not pools:
        raise RuntimeError("Database pools are not initialized (lifespan not active)")
    return pools


def _ro_pool() -> AsyncConnectionPool:
    return _pools()["ro"]


def _rw_pool() -> AsyncConnectionPool:
    return _pools()["rw"]


@mcp.tool()
async def list_alerts(
    severity: Severity,
    limit: Annotated[int, Field(ge=1, le=100)] = 25,
) -> list[AlertRecord]:
    try:
        return await list_alerts_impl(_ro_pool(), severity=severity, limit=limit)
    except Exception as exc:
        _raise_tool_error(exc)


@mcp.tool()
async def update_alert_status(
    alert_id: str,
    new_status: AlertStatus,
    actor: str,
    incident_id: str,
    reason: str,
) -> AlertRecord:
    try:
        meta = WriteMeta(actor=actor, incident_id=incident_id, reason=reason)
        return await update_alert_status_impl(_rw_pool(), alert_id=alert_id, new_status=new_status, meta=meta)
    except Exception as exc:
        _raise_tool_error(exc)


@mcp.tool()
async def get_device_posture(device_id: str) -> DevicePosture:
    try:
        return await get_device_posture_impl(_ro_pool(), device_id=device_id)
    except Exception as exc:
        _raise_tool_error(exc)


@mcp.tool()
async def search_devices_by_ip(ip_address: str) -> list[DevicePosture]:
    try:
        return await search_devices_by_ip_impl(_ro_pool(), ip_address=ip_address)
    except Exception as exc:
        _raise_tool_error(exc)


@mcp.tool()
async def query_audit_logs(
    incident_id: str,
    limit: Annotated[int, Field(ge=1, le=200)] = 50,
) -> list[AuditEntry]:
    try:
        return await query_audit_logs_impl(_ro_pool(), incident_id=incident_id, limit=limit)
    except Exception as exc:
        _raise_tool_error(exc)


@mcp.tool()
async def append_audit_entry(
    incident_id: str,
    action: str,
    actor: str,
    reason: str,
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    try:
        meta = WriteMeta(actor=actor, incident_id=incident_id, reason=reason)
        return await append_audit_entry_impl(_rw_pool(), action=action, meta=meta, details=details)
    except Exception as exc:
        _raise_tool_error(exc)


if __name__ == "__main__":
    mcp.run(transport="stdio")