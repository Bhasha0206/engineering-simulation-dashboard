import csv, hashlib
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Project, Component, RevisionResult, Sample, Demand
from .assessment import calculate_summary, DataValidationError
from .config import INPUT_DIR, PROJECT_NAME, LIMIT_MM

EXPECTED_HEADERS = ("Frequency [Hz]", "Magnitude [mm]")

def _read_csv(path: Path):
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if tuple(reader.fieldnames or ()) != EXPECTED_HEADERS:
                raise DataValidationError(f"Expected columns {EXPECTED_HEADERS}; found {reader.fieldnames}")
            rows = []
            for line, row in enumerate(reader, start=2):
                try:
                    rows.append((float(row[EXPECTED_HEADERS[0]]), float(row[EXPECTED_HEADERS[1]])))
                except (TypeError, ValueError):
                    raise DataValidationError(f"Line {line}: frequency and magnitude must be numeric")
        return calculate_summary(rows)
    except UnicodeDecodeError as exc:
        raise DataValidationError("File is not valid UTF-8/UTF-8-BOM CSV") from exc

def sync_inputs(db: Session, input_dir: Path = INPUT_DIR, project_name: str = PROJECT_NAME, seed_demands: bool = True):
    """Synchronize <input>/<revision>/<component>.csv. Hashes make unchanged files no-ops."""
    report = {"created": 0, "updated": 0, "unchanged": 0, "failed": [], "discovered": 0, "seeded_demands": 0}
    if not input_dir.exists():
        return {**report, "failed": [{"file": str(input_dir), "error": "Input directory does not exist"}]}
    project = db.scalar(select(Project).where(Project.name == project_name))
    if project is None:
        project = Project(name=project_name); db.add(project); db.flush()
    files = sorted(input_dir.glob("*/**/*.csv"))
    # The supported convention is exactly one revision folder followed by a component CSV.
    files = [p for p in files if len(p.relative_to(input_dir).parts) == 2]
    report["discovered"] = len(files)
    for path in files:
        rel = path.relative_to(input_dir).as_posix()
        revision, component_filename = path.relative_to(input_dir).parts
        component_name = Path(component_filename).stem
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            summary = _read_csv(path)
            component = db.scalar(select(Component).where(Component.project_id == project.id, Component.name == component_name))
            if component is None:
                component = Component(project_id=project.id, name=component_name); db.add(component); db.flush()
            result = db.scalar(select(RevisionResult).where(RevisionResult.component_id == component.id, RevisionResult.revision == revision))
            if result and result.source_hash == digest:
                report["unchanged"] += 1
                continue
            if result is None:
                result = RevisionResult(component_id=component.id, revision=revision, source_path=rel, source_hash=digest,
                    sample_count=summary["sample_count"], peak_frequency_hz=summary["peak_frequency_hz"], peak_magnitude_mm=summary["peak_magnitude_mm"],
                    assessed_peak_frequency_hz=summary["assessed_peak_frequency_hz"], assessed_peak_magnitude_mm=summary["assessed_peak_magnitude_mm"], assessment_status=summary["assessment_status"])
                db.add(result); db.flush(); report["created"] += 1
            else:
                result.source_path, result.source_hash = rel, digest
                result.sample_count = summary["sample_count"]
                result.peak_frequency_hz, result.peak_magnitude_mm = summary["peak_frequency_hz"], summary["peak_magnitude_mm"]
                result.assessed_peak_frequency_hz, result.assessed_peak_magnitude_mm = summary["assessed_peak_frequency_hz"], summary["assessed_peak_magnitude_mm"]
                result.assessment_status = summary["assessment_status"]
                result.samples.clear(); db.flush(); report["updated"] += 1
            result.samples.extend([Sample(frequency_hz=f, magnitude_mm=m) for f, m in summary["samples"]])
        except Exception as exc:
            report["failed"].append({"file": rel, "error": str(exc)})
    db.flush()
    if seed_demands:
        # One initial demand per component, anchored to its rev1 failed finding. Never replace or auto-resolve it.
        for component in db.scalars(select(Component).where(Component.project_id == project.id)).all():
            origin = db.scalar(select(RevisionResult).where(RevisionResult.component_id == component.id, RevisionResult.revision == "rev1"))
            existing = db.scalar(select(Demand).where(Demand.component_id == component.id, Demand.origin_type == "finding", Demand.origin_result_id == (origin.id if origin else -1)))
            if origin and origin.assessment_status == "FAIL" and existing is None:
                db.add(Demand(component_id=component.id, description=f"Investigate the {component.name} displacement peak and identify a design or analysis change to bring the 0–50 Hz response to ≤ {LIMIT_MM:g} mm.", status="Open", origin_type="finding", origin_result_id=origin.id, origin_metric="Maximum magnitude in 0–50 Hz", origin_value_mm=origin.assessed_peak_magnitude_mm, origin_frequency_hz=origin.assessed_peak_frequency_hz, origin_limit_mm=LIMIT_MM))
                report["seeded_demands"] += 1
    db.commit()
    return report
