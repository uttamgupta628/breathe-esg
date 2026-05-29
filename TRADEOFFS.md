# Tradeoffs — Three things deliberately not built

## 1. Automated emission factor database with versioning

**What it would mean**: Instead of hardcoded EF constants in `parsers.py`, a proper system would have an `EmissionFactor` table with source, version, effective date, gas type (CO2, CH4, N2O, etc.), and GWP conversions. Users could update the EF database and re-run calculations over historical rows to see how totals change. DEFRA releases annual updates; India CEA releases annual grid EFs.

**Why not built**: This is 2-3 days of work on its own — the EF model alone has significant complexity (unit handling per gas, GWP AR4 vs AR5 vs AR6 choices, geographic hierarchy for grid EFs). The prototype demonstrates the correct architectural pattern (activity_value is stored separately from co2e_kg, so re-calculation is possible) but the re-run trigger is not implemented.

**What I'd do in production**: An `EmissionFactor` model with `(category, subcategory, region, effective_from, effective_to, source_version)` as the key. A management command to bulk-import DEFRA/EPA/CEA factor sheets. A `recalculate_rows` Celery task that fans out over all rows for a tenant when factors are updated.

---

## 2. Role-based access control enforcement

**What it would mean**: Auditors should see approved rows only (read-only). Analysts can approve/reject/flag. Admins can edit raw values. Currently all authenticated users of a tenant share the same permissions.

**Why not built**: Adding DRF permission classes per endpoint is straightforward but requires agreement on the exact permission matrix with the PM (can an analyst reject their own uploads? can an auditor add notes?). That conversation hasn't happened, so I've modelled the roles (`analyst`, `admin`, `auditor` in `UserProfile`) without enforcing them, so the discussion can happen with real data in front of the stakeholders.

**What I'd do in production**: Custom DRF permission classes (`IsAnalyst`, `IsAuditor`) checked per action. An `auditor` hitting the `approve` endpoint gets 403. Implemented in a day once the permission matrix is agreed.

---

## 3. Async ingestion with Celery + progress tracking

**What it would mean**: For large files (a year of SAP data can be 100k+ rows), the current synchronous upload blocks the HTTP request for potentially 30-60 seconds. A production system would: accept the file upload, create a batch record immediately, queue a Celery task for parsing, and let the client poll a `/api/batches/{id}/status/` endpoint for progress.

**Why not built**: Celery requires a broker (Redis or RabbitMQ) which adds infrastructure complexity unsuitable for a 4-day prototype. The sample files are small (10-50 rows), so synchronous parsing is fine. The batch model is already designed to support this pattern — `IngestionBatch.status` starts as `'pending'` (from the ingest task's perspective, not the review workflow's) and the counts are written after parsing completes. Swapping the sync call for a Celery task would be a one-day change once infrastructure is in place.

