import pytest
from daily.web import app

def test_index_returns_200():
    """Test that the main dashboard page returns HTTP 200, not 403."""
    with app.test_client() as client:
        response = client.get("/")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert response.status_code != 403
        assert b"Daily Dashboard" in response.data

def test_add_note_form():
    """Basic test that POST to /note works (form submission). Cleans up after."""
    with app.test_client() as client:
        headers = {"X-Requested-With": "XMLHttpRequest"}
        note_id = None
        try:
            response = client.post("/note", data={"text": "Test note from unit test"}, headers=headers)
            assert response.status_code == 200
            data = response.get_json() or {}
            note_id = (data.get("note") or {}).get("id")
            assert note_id, "Expected note id in JSON response for AJAX"
            assert b"Note saved" in response.data or b"Daily Dashboard" in response.data or response.is_json
        finally:
            if note_id:
                client.post(f"/note/{note_id}/delete", headers=headers)

def test_add_task_and_mark_done():
    """Test task add and mark done forms. Cleans up the test task after."""
    with app.test_client() as client:
        headers = {"X-Requested-With": "XMLHttpRequest"}
        tid = None
        try:
            # Add task (AJAX to get ID back)
            resp = client.post("/task", data={"text": "Test task"}, headers=headers)
            assert resp.status_code == 200
            data = resp.get_json() or {}
            tid = (data.get("task") or {}).get("id")
            assert tid, "Expected task id in JSON for AJAX add"

            # Mark done (now that we have ID)
            md = client.post(f"/task/{tid}/done", headers=headers)
            assert md.status_code == 200

            # Delete to clean up (works even if done)
            del_resp = client.post(f"/task/{tid}/delete", headers=headers)
            assert del_resp.status_code == 200

            # (AJAX add returns JSON success, not full HTML; prior weak "in page" check no longer applies)
        finally:
            # Extra safety if earlier steps failed
            if tid:
                try:
                    client.post(f"/task/{tid}/delete", headers=headers)
                except Exception:
                    pass

# Note: Full server binding test would require threading + requests + graceful shutdown,
# which is complex for dev server. The test_client covers the app logic without OS binding issues.
# If 403 happens at runtime, it's usually port conflict or browser policy (use --host 0.0.0.0).

def test_find_available_port():
    """Test that the port finder works and returns a valid port."""
    from daily.web import _find_available_port
    port = _find_available_port(5100, max_attempts=5)
    assert 5100 <= port < 5105
    # Try to actually bind to confirm it's free (should succeed)
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", port))  # should not raise
        s.close()