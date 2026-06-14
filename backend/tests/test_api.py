# -*- coding: utf-8 -*-
"""Z-code Enterprise API Test Suite."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database.connection import Base, get_db

# Test database configuration
TEST_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


class TestHealthCheck:
    def test_root(self):
        response = client.get("/")
        assert response.status_code == 200
        assert "Z-code Enterprise" in response.json()["message"]

    def test_health(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestAuthAPI:
    def _register_and_login(self, username="testuser", password="test123"):
        client.post("/api/v1/auth/register", json={
            "username": username,
            "password": password,
            "display_name": f"Test {username}"
        })
        resp = client.post("/api/v1/auth/login", json={
            "username": username,
            "password": password
        })
        return resp.json()

    def test_register_and_login(self):
        result = self._register_and_login()
        assert "access_token" in result
        assert result["user"]["username"] == "testuser"

    def test_login_wrong_password(self):
        client.post("/api/v1/auth/register", json={
            "username": "user1",
            "password": "pass123"
        })
        response = client.post("/api/v1/auth/login", json={
            "username": "user1",
            "password": "wrongpass"
        })
        assert response.status_code == 401

    def test_create_identity(self):
        token = self._register_and_login()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/api/v1/auth/identities", json={
            "name": "Test Identity",
            "description": "Test identity for testing"
        }, headers=headers)
        assert response.status_code == 200
        assert response.json()["name"] == "Test Identity"

    def test_list_identities(self):
        token = self._register_and_login()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        client.post("/api/v1/auth/identities", json={"name": "Identity1"}, headers=headers)
        client.post("/api/v1/auth/identities", json={"name": "Identity2"}, headers=headers)
        response = client.get("/api/v1/auth/identities", headers=headers)
        assert response.status_code == 200
        assert len(response.json()) >= 2


class TestQAAPI:
    def _get_token(self):
        client.post("/api/v1/auth/register", json={
            "username": "qa_user",
            "password": "qa123"
        })
        resp = client.post("/api/v1/auth/login", json={
            "username": "qa_user",
            "password": "qa123"
        })
        return resp.json()["access_token"]

    def test_ask_question(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/api/v1/qa/ask", json={
            "question": "What is Z-code?"
        }, headers=headers)
        assert response.status_code == 200
        result = response.json()
        assert "answer" in result
        assert "confidence" in result
        assert "history_id" in result

    def test_get_history(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        client.post("/api/v1/qa/ask", json={"question": "Question 1"}, headers=headers)
        client.post("/api/v1/qa/ask", json={"question": "Question 2"}, headers=headers)
        response = client.get("/api/v1/qa/history", headers=headers)
        assert response.status_code == 200
        assert len(response.json()) >= 2

    def test_submit_feedback(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        ask_resp = client.post("/api/v1/qa/ask", json={
            "question": "Test feedback question"
        }, headers=headers)
        history_id = ask_resp.json()["history_id"]
        response = client.post(f"/api/v1/qa/history/{history_id}/feedback", json={
            "feedback": "positive"
        }, headers=headers)
        assert response.status_code == 200


class TestKnowledgeBaseAPI:
    def _get_token(self):
        client.post("/api/v1/auth/register", json={
            "username": "kb_user",
            "password": "kb123"
        })
        resp = client.post("/api/v1/auth/login", json={
            "username": "kb_user",
            "password": "kb123"
        })
        return resp.json()["access_token"]

    def test_create_kb(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/api/v1/kb/", json={
            "name": "Test Knowledge Base",
            "description": "For testing"
        }, headers=headers)
        assert response.status_code == 200
        assert response.json()["name"] == "Test Knowledge Base"

    def test_get_kb_tree(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        client.post("/api/v1/kb/", json={"name": "KB1"}, headers=headers)
        client.post("/api/v1/kb/", json={"name": "KB2"}, headers=headers)
        response = client.get("/api/v1/kb/tree", headers=headers)
        assert response.status_code == 200
        assert "tree" in response.json()

    def test_rename_kb(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        create_resp = client.post("/api/v1/kb/", json={"name": "Original Name"}, headers=headers)
        kb_id = create_resp.json()["id"]
        response = client.put(f"/api/v1/kb/{kb_id}/rename?new_name=New Name", headers=headers)
        assert response.status_code == 200

    def test_delete_kb(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        create_resp = client.post("/api/v1/kb/", json={"name": "To Delete"}, headers=headers)
        kb_id = create_resp.json()["id"]
        response = client.delete(f"/api/v1/kb/{kb_id}", headers=headers)
        assert response.status_code == 200


class TestWorkspaceAPI:
    def _get_token(self):
        client.post("/api/v1/auth/register", json={
            "username": "ws_user",
            "password": "ws123"
        })
        resp = client.post("/api/v1/auth/login", json={
            "username": "ws_user",
            "password": "ws123"
        })
        return resp.json()["access_token"]

    def test_get_status(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/api/v1/workspace/status", headers=headers)
        assert response.status_code == 200
        result = response.json()
        assert "goal" in result
        assert "plan" in result
        assert "computerUse" in result

    def test_update_goal(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.put("/api/v1/workspace/goal", json={
            "title": "Test Goal",
            "status": "active",
            "summary": "Testing workspace"
        }, headers=headers)
        assert response.status_code == 200
        assert response.json()["goal"]["title"] == "Test Goal"

    def test_update_plan(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.put("/api/v1/workspace/plan", json={
            "current_step": "Step 1",
            "steps": ["Step 1", "Step 2", "Step 3"]
        }, headers=headers)
        assert response.status_code == 200
        assert response.json()["plan"]["currentStep"] == "Step 1"

    def test_update_computer_use(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.put("/api/v1/workspace/computer-use", json={
            "status": "active",
            "active_tools": ["terminal", "browser"]
        }, headers=headers)
        assert response.status_code == 200
        assert response.json()["computerUse"]["status"] == "active"

    def test_list_files(self):
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/api/v1/workspace/files", headers=headers)
        assert response.status_code == 200
        assert "files" in response.json()
