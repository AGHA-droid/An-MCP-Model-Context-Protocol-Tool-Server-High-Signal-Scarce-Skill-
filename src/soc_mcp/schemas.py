from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class AlertStatus(str, Enum):
    open = "open"
    triaging = "triaging"
    contained = "contained"
    resolved = "resolved"
    false_positive = "false_positive"


class WriteMeta(BaseModel):
    actor: str = Field(min_length=1, max_length=120)
    incident_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=3, max_length=500)


class AlertRecord(BaseModel):
    id: str
    device_id: str
    severity: str
    status: str
    title: str
    created_at: str
    updated_at: str


class DevicePosture(BaseModel):
    id: str
    hostname: str
    ip_address: str
    os_family: str
    isolation_status: str
    last_seen: str


class AuditEntry(BaseModel):
    id: int
    incident_id: str
    actor: str
    action: str
    reason: str
    details: dict[str, Any]
    created_at: str