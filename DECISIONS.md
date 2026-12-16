# Engineering decisions

## Scope and assumptions

- The uploaded data has one root, revision folders, and component-named CSVs, but no project metadata. The MVP models the input root as a single project (`Engineering Simulation`). A future multi-project import should add a project manifest or require an explicit project mapping rather than guess from folder names.
- Revision labels are preserved as supplied. For display, labels ending in an integer are ordered numerically (`rev2` before `rev10`); other labels sort after numeric revisions. The database key is component plus exact revision label.
- Component names come from CSV filenames. PNG files with matching names are served as optional component illustrations; they do not influence calculations.
- CSV headers must exactly match `Frequency [Hz]` and `Magnitude [mm]`. Units are treated as declared by the source file; the app does not perform unit conversion.
- Frequency and magnitude must be finite and non-negative. Duplicate frequency samples are rejected because there is no domain rule for resolving duplicates. Samples are sorted by frequency after ingestion.
- No interpolation is performed. The assessment uses only supplied samples with frequency in the inclusive interval 0–50 Hz. The limit comparison is inclusive (`<= 15 mm`).
- A full-response peak (all measured frequencies) and an assessed peak (0–50 Hz) are separate fields to avoid accidentally assessing an out-of-band peak.

## Data and ingestion

SQLite is selected for the MVP because the dataset is small, deployment is simple, the relational links and transactions are useful, and no separate database service is required. SQLAlchemy keeps the persistence layer portable to PostgreSQL if concurrent use or deployment needs grow. SQLite is not intended as the final choice for a high-write multi-user service.

Each imported file is identified by `(project, component, revision)` and content hash. A repeat import with the same hash is a no-op. A changed file updates the same result record and replaces its samples. This prevents duplicate revisions and samples while preserving the revision identity. Import failures are collected per file. A bad file does not create or overwrite a valid result. A file removed from the source directory is not automatically deleted from the database, since silently erasing engineering history would be risky.

The sync trigger is explicit: the UI's **Sync inputs** button, `POST /api/admin/sync`, or `python -m app.ingest`. There is no implicit scan on every page load. The backend serves only database records; the browser never parses CSVs.

For the requested example workflow, the first import creates one demand per component whose `rev1` result fails. These demands remain anchored to the origin result even as later revision results are added. Later results update the latest-observed fields in the API response, not the demand status. Demand resolution remains a human decision.

## Assessment and visualization

The primary plot shows frequency (Hz) against magnitude (mm) over the complete sample range, because high-frequency behavior is still useful context. A horizontal 15 mm reference line and vertical 50 Hz assessment boundary make the criterion visible. KPI cards distinguish the assessed peak from the peak across all frequencies. The chart tooltip exposes sample values and frequency.

Revision comparison overlays both curves and shows the assessed-peak delta in millimetres and percent, the frequency shift, and the pass/fail transition. “Improved” and “degraded” are deliberately based only on the assessed peak magnitude. They are not broad judgments about all engineering performance dimensions.

PASS/FAIL is labelled as the stated review criterion, not component safety or production readiness. The UI repeats the 0–50 Hz range and 15 mm threshold and includes a disclaimer.

## Demand traceability

A finding-origin demand stores the exact source result ID and copies the triggering metric, value, frequency, and limit into immutable origin fields. Revision history is attached through the component relationship. The demand's status and description are editable; origin metadata is not. A manually created demand has no source finding and is marked `manual`.

The MVP provides list, create, and update endpoints. It does not yet support assignment, due dates, comments, attachments, approval workflows, audit-event history, or deleting demands. Those are reasonable next steps before team-wide deployment.

## Alternatives considered

- **CSV reads directly from React:** rejected because it would bypass validation, database persistence, and consistent API calculations.
- **Re-import every file into new revision rows:** rejected because repeated syncs would create duplicate revision/sample history.
- **Automatically resolve a demand when a later revision passes:** rejected because a numerical pass is not equivalent to engineering sign-off.
- **Interpolate or smooth samples:** rejected because the prompt provides no interpolation or smoothing policy and either could change the assessed maximum.
- **PostgreSQL from day one:** deferred because SQLite is sufficient for a local MVP and easier to run. PostgreSQL is preferable for concurrent users, managed deployment, and stronger operational controls.
- **A single plot restricted to 50 Hz:** rejected because it would hide useful out-of-band response behavior. Instead, the full response is plotted with the assessed band clearly marked.

## Future improvements

1. Add project manifests and multi-project ingestion with explicit source mapping.
2. Add schema migrations (Alembic), structured logging, import-run records, and an audit log.
3. Add role-based access, authentication, optimistic concurrency, and PostgreSQL for shared deployment.
4. Add file-level validation previews and a downloadable import error report.
5. Add configurable criteria only through versioned, approved engineering rules; store the rule version used for every assessment.
6. Add annotations for peaks, configurable frequency windows, exportable comparison reports, and demand assignment/due dates.
7. Add provenance metadata such as solver/version, units, model revision, boundary conditions, mesh details, and run timestamp.
8. Add automated API tests, frontend component tests, accessibility checks, and CI.

## Questions for an engineering domain expert

- Is 15 mm an absolute displacement magnitude criterion, and is the magnitude column already a scalar amplitude rather than a signed component or vector norm?
- Should 0–50 Hz be assessed using sampled values only, or is interpolation/peak fitting required between sample points?
- Are frequency samples expected to be unique and strictly increasing in the source, or should duplicate frequencies be combined under a specified rule?
- Should each CSV represent a distinct component within one project, or can the directory contain multiple projects and component naming collisions?
- Does “improved” mean only a lower maximum displacement, or should frequency shift, bandwidth, damping, or other response characteristics be included?
- What other criteria (stress, strain, fatigue, modal separation, material allowables, uncertainty, safety factors, etc.) are required before any engineering release decision?
- Should a demand remain open after a later pass until formal review, and what approvals/evidence are required to resolve it?
- Which simulation metadata and source-file retention policies are mandatory for auditability?
