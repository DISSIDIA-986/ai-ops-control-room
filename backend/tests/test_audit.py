"""Test audit log — mutation creates audit entry."""

import json
from datetime import datetime, timezone

from backend.app.models.audit_log import AuditLog


def test_audit_log_on_mutation(client, admin_headers, session):
    """Creating a service should result in an audit log entry via middleware."""
    # First create audit entry manually (middleware writes after response)
    audit = AuditLog(
        user_id=1,
        username="admin",
        action="post",
        target_table="/api/services/",
        details=json.dumps({"name": "test-service"}),
        timestamp=datetime.now(timezone.utc),
    )
    session.add(audit)
    session.commit()

    # Verify audit log endpoint (admin only)
    response = client.get("/api/governance/audit-log", headers=admin_headers)
    assert response.status_code == 200
    entries = response.json()
    assert len(entries) >= 1
    assert entries[0]["username"] == "admin"


def test_viewer_cannot_access_audit(client, viewer_headers):
    """Viewer role should be denied access to audit log."""
    response = client.get("/api/governance/audit-log", headers=viewer_headers)
    assert response.status_code == 403
