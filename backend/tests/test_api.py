from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Project, Component, RevisionResult, Sample


def make_client():
    """Give each test its own temporary SQLite database."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    def override_get_db():
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), engine


def add_sample_project(engine, component_name="Bracket"):
    with Session(engine) as db:
        project = Project(name="Test Project")
        component = Component(name=component_name, project=project)
        result = RevisionResult(
            component=component,
            revision="rev1",
            source_path=f"rev1/{component_name}.csv",
            source_hash="test-hash",
            sample_count=2,
            peak_frequency_hz=10,
            peak_magnitude_mm=18,
            assessed_peak_frequency_hz=10,
            assessed_peak_magnitude_mm=18,
            assessment_status="FAIL",
        )
        result.samples = [
            Sample(frequency_hz=10, magnitude_mm=18),
            Sample(frequency_hz=60, magnitude_mm=3),
        ]
        db.add(project)
        db.commit()


def test_project_revision_and_result_endpoints():
    client, engine = make_client()
    try:
        add_sample_project(engine)

        projects = client.get("/api/projects")
        assert projects.status_code == 200
        assert projects.json()[0]["name"] == "Test Project"

        components = client.get("/api/projects/1/components")
        assert components.status_code == 200
        assert components.json()[0]["name"] == "Bracket"

        revisions = client.get("/api/components/1/revisions")
        assert revisions.status_code == 200
        assert revisions.json()[0]["assessment_status"] == "FAIL"

        result_id = revisions.json()[0]["id"]
        detail = client.get(f"/api/results/{result_id}")
        assert detail.status_code == 200
        assert len(detail.json()["samples"]) == 2
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_demand_creation_update_and_origin_validation():
    client, engine = make_client()
    try:
        add_sample_project(engine, "Housing")

        created = client.post("/api/demands", json={
            "component_id": 1,
            "description": "Investigate the high displacement peak",
            "origin_result_id": 1,
        })
        assert created.status_code == 201
        demand = created.json()
        assert demand["origin_type"] == "finding"
        assert demand["origin_revision"] == "rev1"
        assert demand["origin_value_mm"] == 18

        updated = client.patch(f"/api/demands/{demand['id']}", json={
            "status": "In Progress",
            "description": "Check the component mounting conditions",
        })
        assert updated.status_code == 200
        assert updated.json()["status"] == "In Progress"
        assert updated.json()["origin_revision"] == "rev1"

        invalid = client.post("/api/demands", json={
            "component_id": 1,
            "description": "Invalid origin",
            "origin_result_id": 999,
        })
        assert invalid.status_code == 400
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
