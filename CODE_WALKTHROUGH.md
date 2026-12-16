# Code walkthrough

This guide describes the code in this project in the same order the application uses it.

## 1. Overall flow

1. An engineer places CSV files under `Inputs/<revision>/`.
2. The importer reads and validates each file.
3. The assessment function calculates the full-response peak and the 0–50 Hz peak.
4. SQLAlchemy stores the revision summary and its individual samples in SQLite.
5. FastAPI returns database records as JSON.
6. React requests that JSON and displays charts, comparisons, and demands.

The browser does not read CSV files. CSV files are only the import source.

## 2. Backend files

### `backend/app/assessment.py`

`calculate_summary(samples)` is the engineering rule in code:

- It rejects an empty list.
- It rejects non-finite or negative values.
- It rejects duplicate frequency values.
- It sorts the samples by frequency.
- It finds the largest magnitude across all frequencies.
- It separately finds the largest magnitude where frequency is between 0 and 50 Hz, inclusive.
- It returns `PASS` when that assessed peak is at most 15 mm; otherwise it returns `FAIL`.

Why two peaks? A value above 50 Hz should remain visible in the chart but must not affect this assignment's pass/fail rule.

### `backend/app/ingestion.py`

`_read_csv(path)` checks the two required column names and converts each row into a pair of numbers. It passes those pairs to `calculate_summary`.

`sync_inputs(...)` searches for CSV files one folder below the input directory. It uses the revision folder as the revision label and the filename as the component name.

For each file, it calculates a SHA-256 hash:
- Same hash: the file is unchanged, so it is skipped.
- New component/revision: a new result is stored.
- Existing component/revision with a different hash: the existing summary is updated and its samples are replaced.

This is why repeating the import does not create another copy of the same revision. A failed file is reported in the `failed` list.

The first import can create one demand from a failed `rev1` finding per component. Later revisions update the history returned for that demand; they do not automatically resolve it.

### `backend/app/models.py`

These SQLAlchemy models describe the database tables:
- `Project` groups components.
- `Component` belongs to a project.
- `RevisionResult` belongs to a component and stores the summary for one revision.
- `Sample` stores each frequency/magnitude measurement for a result.
- `Demand` stores an engineering follow-up item and, when applicable, the ID and copied metric details of its original finding.

The unique constraints prevent duplicate component names within a project, duplicate revisions for one component, and duplicate frequency samples within one result.

### `backend/app/database.py`

This file creates the SQLAlchemy engine and database sessions. SQLite is suitable for this small local MVP because it does not need a separate database server. SQLAlchemy makes it possible to move to PostgreSQL later.

### `backend/app/main.py`

This file defines the FastAPI endpoints. For example:
- `GET /api/projects` lists projects.
- `GET /api/results/{result_id}` returns a revision and its samples.
- `GET /api/compare` returns two revisions and their metric differences.
- `GET /api/demands` lists follow-up items.
- `POST /api/demands` creates a demand.
- `PATCH /api/demands/{demand_id}` changes its description or status.
- `POST /api/admin/sync` runs the importer.

The endpoint functions call the database and return JSON. They do not parse CSV files during normal page use.

## 3. Frontend files

### `frontend/src/main.jsx`

This is the React entry point. It finds the HTML element with ID `root` and renders the main `App` component.

### `frontend/src/App.jsx`

This is the main dashboard component. Its state holds the selected project, component, revision, comparison, demands, filters, and form values.

The `api()` helper sends HTTP requests to FastAPI and turns unsuccessful responses into readable errors. React state changes cause the page to update when an engineer selects a different revision or edits a demand.

The chart uses Recharts. The horizontal reference line represents 15 mm and the vertical reference line represents 50 Hz.

### `frontend/src/styles.css`

This file contains the dashboard layout, colors, spacing, table styles, chart sizing, and responsive rules.

### `frontend/vite.config.js`

Vite serves the React development app. Its proxy sends `/api` and `/assets` requests to FastAPI on port 8000.

## 4. Tests

Run the tests from the backend directory:

```bash
pytest -q
```

- `test_assessment.py` checks the inclusive 50 Hz boundary, the 15 mm threshold, invalid values, duplicate frequencies, and missing assessment samples.
- `test_ingestion.py` checks repeat imports, changed-file updates, preserved demand origins, and malformed CSV reporting.
- `test_api.py` checks project/revision/result endpoints, demand creation, demand updates, and invalid origin links.

The tests use temporary SQLite databases so they do not change the application's real `simulation.db`.

## 5. Important limitations to explain

This app checks only the displacement criterion supplied in the assignment. A PASS means only that the sampled maximum from 0 to 50 Hz is no greater than 15 mm. It does not prove that a component is safe or ready for production.

The importer does not interpolate between measured frequencies. It assesses the supplied samples only. The project name is configured as one project because the supplied folder structure does not identify multiple projects.
