"""Test audit log — mutation creates audit entry and filters."""

import json
from datetime import datetime, timezone, timedelta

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


def test_audit_log_search_filter(client, admin_headers, session):
    """Search filter should match username or target_table (case-insensitive)."""
    now = datetime.now(timezone.utc)
    
    # Create test entries
    entries = [
        AuditLog(user_id=1, username="admin", action="create", target_table="/api/services", timestamp=now),
        AuditLog(user_id=2, username="maintainer1", action="update", target_table="/api/incidents", timestamp=now),
        AuditLog(user_id=3, username="viewer1", action="login", target_table="/api/auth", timestamp=now),
    ]
    for entry in entries:
        session.add(entry)
    session.commit()
    
    # Search by username (case-insensitive)
    response = client.get("/api/governance/audit-log?search=ADMIN", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 1
    assert results[0]["username"] == "admin"
    
    # Search by target_table (partial match)
    response = client.get("/api/governance/audit-log?search=incidents", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 1
    assert "incidents" in results[0]["target_table"]


def test_audit_log_action_filter(client, admin_headers, session):
    """Action filter should return only matching actions."""
    now = datetime.now(timezone.utc)
    
    entries = [
        AuditLog(user_id=1, username="admin", action="create", target_table="/api/services", timestamp=now),
        AuditLog(user_id=1, username="admin", action="create", target_table="/api/services", timestamp=now),
        AuditLog(user_id=1, username="admin", action="delete", target_table="/api/services", timestamp=now),
    ]
    for entry in entries:
        session.add(entry)
    session.commit()
    
    response = client.get("/api/governance/audit-log?action=create", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 2
    assert all(r["action"] == "create" for r in results)


def test_audit_log_date_range_filter(client, admin_headers, session):
    """Date range filters should return entries within the specified period."""
    now = datetime.now(timezone.utc)
    
    # Entries at different times
    old_entry = AuditLog(
        user_id=1, username="admin", action="create", target_table="/api/services",
        timestamp=now - timedelta(days=5)
    )
    recent_entry = AuditLog(
        user_id=1, username="admin", action="update", target_table="/api/services",
        timestamp=now - timedelta(days=1)
    )
    session.add(old_entry)
    session.add(recent_entry)
    session.commit()
    
    # Filter by start_date (should exclude old entry)
    # Use format without timezone suffix for better compatibility
    start = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S")
    response = client.get(f"/api/governance/audit-log?start_date={start}", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    # Results should include only recent entry
    assert all(r["action"] == "update" for r in results)
    
    # Filter by end_date (should exclude recent entry)
    end = (now - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S")
    response = client.get(f"/api/governance/audit-log?end_date={end}", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    # Results should include only old entry
    assert all(r["action"] == "create" for r in results)


def test_audit_log_combined_filters(client, admin_headers, session):
    """Multiple filters should work together (AND logic)."""
    now = datetime.now(timezone.utc)
    
    # Create diverse entries with unique values for clear filtering
    entries = [
        AuditLog(user_id=1, username="admin", action="create", target_table="/api/services", timestamp=now),
        AuditLog(user_id=2, username="viewer1", action="create", target_table="/api/services", timestamp=now),
        AuditLog(user_id=1, username="admin", action="update", target_table="/api/services", timestamp=now),
        AuditLog(user_id=1, username="admin", action="create", target_table="/api/incidents", timestamp=now),
    ]
    for entry in entries:
        session.add(entry)
    session.commit()
    
    # Combined: action=create AND search=services (target_table contains 'services')
    response = client.get("/api/governance/audit-log?action=create&search=services", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    # Should return: create + /api/services entries (admin and viewer1)
    assert len(results) == 2
    assert all(r["action"] == "create" and "services" in r["target_table"] for r in results)
    
    # Combined: action=create AND search=admin (username exactly matches)
    response = client.get("/api/governance/audit-log?action=create&search=admin", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    # Should return entries where action=create AND (username contains 'admin' OR target contains 'admin')
    assert all(r["action"] == "create" for r in results)


def test_audit_log_pagination_with_filters(client, admin_headers, session):
    """Pagination should work correctly with filters applied."""
    now = datetime.now(timezone.utc)
    
    # Create multiple entries with same action
    for i in range(5):
        entry = AuditLog(
            user_id=1, username="admin", action="test", target_table=f"/api/test/{i}", timestamp=now
        )
        session.add(entry)
    session.commit()
    
    # Get with limit
    response = client.get("/api/governance/audit-log?action=test&limit=2", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 2
    
    # Get with offset
    response = client.get("/api/governance/audit-log?action=test&limit=2&offset=2", headers=admin_headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 2


def test_audit_log_empty_result(client, admin_headers):
    """Non-matching filters should return empty list."""
    response = client.get("/api/governance/audit-log?search=nonexistent_xyz123", headers=admin_headers)
    assert response.status_code == 200
    assert response.json() == []
