from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select
from pathlib import Path
from .database import Base, engine, get_db
from .models import Project, Component, RevisionResult, Sample, Demand
from .schemas import DemandCreate, DemandUpdate
from .ingestion import sync_inputs
from .config import INPUT_DIR, LIMIT_MM, ASSESSMENT_MAX_HZ

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Engineering Simulation Results API", version="1.0.0", description="Database-backed frequency response review and engineering demand tracking.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
if INPUT_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(INPUT_DIR)), name="assets")

@app.get("/api/health")
def health(): return {"status": "ok", "assessment": {"limit_mm": LIMIT_MM, "frequency_min_hz": 0, "frequency_max_hz": ASSESSMENT_MAX_HZ}}

@app.post("/api/admin/sync")
def sync(db: Session = Depends(get_db)):
    """Explicitly trigger a full input-directory scan; safe to call repeatedly."""
    return sync_inputs(db)

@app.get("/api/projects")
def projects(db: Session = Depends(get_db)):
    items = db.scalars(select(Project).order_by(Project.name)).all()
    return [{"id": p.id, "name": p.name, "component_count": len(p.components), "revision_count": sum(len(c.revisions) for c in p.components)} for p in items]

@app.get("/api/projects/{project_id}/components")
def components(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project: raise HTTPException(404, "Project not found")
    return [{"id": c.id, "name": c.name, "image_url": f"/assets/{c.name}.png", "revisions": sorted([r.revision for r in c.revisions], key=_rev_key)} for c in sorted(project.components, key=lambda x: x.name)]

def _rev_key(value):
    import re
    match = re.search(r"(\d+)$", value)
    return (int(match.group(1)) if match else 10**9, value)

def _result_payload(r, include_samples=True):
    data = {"id": r.id, "project": r.component.project.name, "project_id": r.component.project_id, "component": r.component.name, "component_id": r.component_id, "revision": r.revision, "source_path": r.source_path, "imported_at": r.imported_at.isoformat() if r.imported_at else None, "sample_count": r.sample_count, "peak_frequency_hz": r.peak_frequency_hz, "peak_magnitude_mm": r.peak_magnitude_mm, "assessed_peak_frequency_hz": r.assessed_peak_frequency_hz, "assessed_peak_magnitude_mm": r.assessed_peak_magnitude_mm, "assessment_status": r.assessment_status, "limit_mm": LIMIT_MM, "assessment_range_hz": [0, ASSESSMENT_MAX_HZ]}
    if include_samples: data["samples"] = [{"frequency_hz": s.frequency_hz, "magnitude_mm": s.magnitude_mm} for s in r.samples]
    return data

@app.get("/api/components/{component_id}/revisions")
def revisions(component_id: int, db: Session = Depends(get_db)):
    component = db.get(Component, component_id)
    if not component: raise HTTPException(404, "Component not found")
    results = sorted(component.revisions, key=lambda r: _rev_key(r.revision))
    return [_result_payload(r, False) for r in results]

@app.get("/api/results/{result_id}")
def result_detail(result_id: int, db: Session = Depends(get_db)):
    r = db.get(RevisionResult, result_id)
    if not r: raise HTTPException(404, "Revision result not found")
    return _result_payload(r)

@app.get("/api/compare")
def compare(component_id: int, base_revision: str, target_revision: str, db: Session = Depends(get_db)):
    component = db.get(Component, component_id)
    if not component: raise HTTPException(404, "Component not found")
    by_rev = {r.revision: r for r in component.revisions}
    if base_revision not in by_rev or target_revision not in by_rev: raise HTTPException(404, "One or both revisions do not exist for this component")
    a, b = by_rev[base_revision], by_rev[target_revision]
    delta = b.assessed_peak_magnitude_mm - a.assessed_peak_magnitude_mm
    return {"project": component.project.name, "component": component.name, "component_id": component.id, "base": _result_payload(a), "target": _result_payload(b), "changes": {"assessed_peak_delta_mm": round(delta, 6), "assessed_peak_percent_change": round((delta / a.assessed_peak_magnitude_mm * 100), 2) if a.assessed_peak_magnitude_mm else None, "peak_frequency_delta_hz": round(b.assessed_peak_frequency_hz - a.assessed_peak_frequency_hz, 6), "status_changed": a.assessment_status != b.assessment_status, "direction": "improved" if delta < 0 else "degraded" if delta > 0 else "unchanged"}}

def _demand_payload(d: Demand):
    c = d.component
    history = [_result_payload(r, False) for r in sorted(c.revisions, key=lambda r: _rev_key(r.revision))]
    latest = history[-1] if history else None
    origin_revision = d.origin_result.revision if d.origin_result else None
    return {"id": d.id, "project": c.project.name, "component": c.name, "component_id": c.id, "description": d.description, "status": d.status, "origin_type": d.origin_type, "origin_revision": origin_revision, "origin_result_id": d.origin_result_id, "origin_metric": d.origin_metric, "origin_value_mm": d.origin_value_mm, "origin_frequency_hz": d.origin_frequency_hz, "origin_limit_mm": d.origin_limit_mm, "revision_history": history, "latest_revision": latest["revision"] if latest else None, "latest_status": latest["assessment_status"] if latest else None, "latest_peak_mm": latest["assessed_peak_magnitude_mm"] if latest else None, "latest_peak_frequency_hz": latest["assessed_peak_frequency_hz"] if latest else None, "created_at": d.created_at.isoformat(), "updated_at": d.updated_at.isoformat()}

@app.get("/api/demands")
def list_demands(status: str | None = Query(default=None), component_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Demand).options(joinedload(Demand.component).joinedload(Component.project), joinedload(Demand.origin_result)).order_by(Demand.created_at.desc())
    if status: stmt = stmt.where(Demand.status == status)
    if component_id: stmt = stmt.where(Demand.component_id == component_id)
    return [_demand_payload(d) for d in db.scalars(stmt).unique().all()]

@app.post("/api/demands", status_code=201)
def create_demand(payload: DemandCreate, db: Session = Depends(get_db)):
    component = db.get(Component, payload.component_id)
    if not component: raise HTTPException(404, "Component not found")
    origin = db.get(RevisionResult, payload.origin_result_id) if payload.origin_result_id else None
    if payload.origin_result_id and (not origin or origin.component_id != component.id): raise HTTPException(400, "Origin result must belong to the selected component")
    d = Demand(component_id=component.id, description=payload.description, status=payload.status, origin_type="finding" if origin else "manual", origin_result_id=origin.id if origin else None, origin_metric="Maximum magnitude in 0–50 Hz" if origin else None, origin_value_mm=origin.assessed_peak_magnitude_mm if origin else None, origin_frequency_hz=origin.assessed_peak_frequency_hz if origin else None, origin_limit_mm=LIMIT_MM if origin else None)
    db.add(d); db.commit(); db.refresh(d)
    return _demand_payload(d)

@app.patch("/api/demands/{demand_id}")
def update_demand(demand_id: int, payload: DemandUpdate, db: Session = Depends(get_db)):
    d = db.get(Demand, demand_id)
    if not d: raise HTTPException(404, "Demand not found")
    if payload.description is not None: d.description = payload.description
    if payload.status is not None: d.status = payload.status
    db.commit(); db.refresh(d)
    return _demand_payload(d)

@app.get("/api/findings")
def failed_findings(db: Session = Depends(get_db)):
    rows = db.scalars(select(RevisionResult).where(RevisionResult.assessment_status == "FAIL").order_by(RevisionResult.component_id, RevisionResult.revision)).all()
    return [_result_payload(r, False) for r in rows]
