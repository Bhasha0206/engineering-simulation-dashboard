# Engineering Simulation Results Dashboard

A full-stack MVP for importing frequency-response CSV files, reviewing component revisions, comparing response curves, and tracking engineering demands.

## Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2, SQLite
- **Frontend:** React, Vite, Recharts
- **Tests:** pytest

## Data model and assumptions

The supplied directory has revision folders (`rev1`, `rev2`, `rev3`) containing component CSVs (`Bracket.csv`, `Housing.csv`, `Lens.csv`). It does not contain a separate project identifier. The MVP therefore treats the supplied input root as one project named **Engineering Simulation**; each CSV filename is a component and each first-level folder is a revision. The project name can be changed with `PROJECT_NAME`.

The assessment is `PASS` if and only if the maximum magnitude among samples with `0 <= frequency_hz <= 50` is `<= 15 mm`. The upper endpoint and threshold are inclusive. Frequencies above 50 Hz remain in the stored samples and plots, and the overall response peak is shown separately from the assessed peak.

The importer expects exactly these headers: `Frequency [Hz]`, `Magnitude [mm]`. It rejects negative values, non-finite values, duplicate frequencies, empty data, missing assessed-range samples, and incompatible headers. It does not interpolate between measured points.

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python -m app.ingest --input-dir ../Inputs
uvicorn app.main:app --reload --port 8000
```

The database is created as `simulation.db` in the project root on first use. Override it with `DATABASE_URL`, for example `sqlite:////absolute/path/simulation.db`.

The API docs are at http://localhost:8000/docs. See `CODE_WALKTHROUGH.md` for a file-by-file explanation.

### 2. Frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` and `/assets` to the FastAPI server.

### 3. Importing later revisions or changed files

Put new files in the same convention:

```text
Inputs/
  rev4/
    Bracket.csv
    Housing.csv
    NewComponent.csv
```

Trigger a sync from the dashboard with **Sync inputs**, or call:

```bash
curl -X POST http://localhost:8000/api/admin/sync
```

You can also run the CLI importer again:

```bash
cd backend
python -m app.ingest --input-dir ../Inputs
```

Sync hashes each file with SHA-256. An unchanged file is a no-op; a changed file updates the existing `(component, revision)` result and replaces its samples in one transaction. New revisions/components are inserted. Import errors are returned per file and do not silently become results. This MVP does not delete database revisions merely because a source file was removed; removal is intentionally not treated as an implicit engineering-history deletion.

On initial ingestion, one demand is created for each component whose `rev1` result fails, anchored to that rev1 finding. Subsequent imports do not create a replacement demand for each revision and do not auto-resolve existing demands. This seeding behavior can be disabled for CLI imports with `--no-seed-demands`.

## Main workflow

1. Select the project and component in the sidebar.
2. Select a revision to inspect its complete frequency-response curve, full-response peak, assessed peak, and 0–50 Hz result.
3. Choose **Compare revisions** to overlay two curves and inspect the assessed peak delta and status transition.
4. Open **Engineering demands** to filter by status or search the register. Edit the description/status, or create a manual demand.
5. From a failed revision's chart, use **Create demand from this finding** to preserve its source result and measured origin.
6. Use **Trace** on a demand to return to the component's revision history.

## API summary

- `GET /api/projects`
- `GET /api/projects/{project_id}/components`
- `GET /api/components/{component_id}/revisions`
- `GET /api/results/{result_id}`
- `GET /api/compare?component_id=1&base_revision=rev1&target_revision=rev2`
- `GET /api/findings`
- `GET /api/demands?status=Open&component_id=1`
- `POST /api/demands`
- `PATCH /api/demands/{demand_id}`
- `POST /api/admin/sync`

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Tests cover inclusive threshold/range handling, above-range peaks, invalid samples, idempotent imports, changed-file replacement, and per-file import errors.

## Limitations

This is an engineering review aid, not a CAE solver or sign-off system. It does not establish safety, fatigue life, stress limits, material allowables, boundary-condition validity, mesh convergence, uncertainty, or regulatory compliance. It also does not interpolate curves, infer whether a design change caused a result, or automatically close a demand. See [`DECISIONS.md`](DECISIONS.md) for the reasoning and domain questions.

## Configuration

Copy `.env.example` to `.env` if you want to keep local settings in one place. The application does not currently load `.env` automatically; export the variables in your shell before starting the backend, or use your process manager's environment configuration. `SIMULATION_INPUT_DIR` should point to the directory containing revision folders.

## Windows ARM64 note

The frontend declares the WebAssembly build of Rollup as its `rollup` dependency. This avoids requiring Rollup's Windows ARM64 native `.node` addon on devices where application-control policy blocks native Node.js extensions. Use `npm.cmd` in PowerShell if script execution policy blocks `npm.ps1`:

```powershell
npm.cmd install
npm.cmd run dev
```

If an organisation's application-control policy blocks Node.js or package files themselves, use an administrator-approved development environment; do not disable the policy.
