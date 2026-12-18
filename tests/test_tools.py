from soc_mcp.schemas import AlertStatus
from soc_mcp.tools.alerts import ALLOWED_TRANSITIONS


def test_invalid_transition_rejected():
    assert AlertStatus.resolved not in ALLOWED_TRANSITIONS[AlertStatus.open]


def test_valid_transition_allowed():
    assert AlertStatus.triaging in ALLOWED_TRANSITIONS[AlertStatus.open]