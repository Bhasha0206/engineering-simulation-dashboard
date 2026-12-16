import csv
from pathlib import Path
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base
from app.ingestion import sync_inputs
from app.models import Project, RevisionResult, Sample, Demand


def make_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()

def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["Frequency [Hz]", "Magnitude [mm]"]); w.writerows(rows)

def test_sync_is_idempotent_and_changed_file_replaces_samples(tmp_path):
    write_csv(tmp_path / "rev1" / "Bracket.csv", [(10, 16), (20, 2)])
    db = make_db()
    first = sync_inputs(db, tmp_path, "Test Project")
    assert first["created"] == 1 and first["seeded_demands"] == 1
    second = sync_inputs(db, tmp_path, "Test Project")
    assert second["unchanged"] == 1 and second["created"] == 0
    write_csv(tmp_path / "rev1" / "Bracket.csv", [(10, 12), (30, 3)])
    third = sync_inputs(db, tmp_path, "Test Project")
    assert third["updated"] == 1
    result = db.scalar(select(RevisionResult))
    assert result.assessment_status == "PASS"
    assert [(s.frequency_hz, s.magnitude_mm) for s in result.samples] == [(10, 12), (30, 3)]
    demand = db.scalar(select(Demand))
    assert demand is not None and demand.status == "Open"
    assert demand.origin_value_mm == 16
    assert len(db.scalars(select(Demand)).all()) == 1

def test_bad_file_reported_without_importing(tmp_path):
    p = tmp_path / "rev1" / "Lens.csv"; p.parent.mkdir(parents=True)
    p.write_text("wrong,columns\n1,2\n")
    db = make_db()
    report = sync_inputs(db, tmp_path, "Test Project")
    assert len(report["failed"]) == 1
    assert db.scalars(select(RevisionResult)).all() == []
