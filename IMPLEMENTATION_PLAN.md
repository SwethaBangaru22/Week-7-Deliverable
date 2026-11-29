# Recruiting Swarm (Portfolio P4) — Implementation Plan

## Context
W07 deliverable: an agentic hiring pipeline (the engine behind hrms.intelliforge.tech).
Flow: **resume PDF → NER parse → pgvector fit score vs JD → Claude drafts personalised outreach → recruiter approves → SendGrid sends → candidate books a Google Calendar slot → record updated.** A Next.js 16 (brief: 14; see progress log) + Clerk recruiter dashboard (kanban, approve/reject, email preview) sits on top, and it deploys to Vercel. Target business impact: 40% higher interview show-up rate, which comes from fast personalised outreach, self-serve booking, and reminders.

The project folder holds only the `Problem Statement` file, so everything here is new.

## Progress log
- **Phase 1 (scaffold) is done.** The plan changed in three places during the build:
  - **Next.js 16 + Clerk v7** replaces Next.js 14. Clerk v7 needs Next 15+, and middleware is now `proxy.ts`. The user approved this.
  - **`cacheComponents` is off**, because every view is per-org.
  - **Local dev uses PGlite + `@electric-sql/pglite-pgvector`**, an embedded Postgres, instead of the docker-compose Postgres, because Docker isn't installed. PGlite auto-migrates on first use; Neon is still the production database. The DB client picks Neon serverless, node-postgres, or PGlite from `DATABASE_URL`.
  - `pipeline_events` gained `org_id` and `candidate_id`, so events from parsing (before an application exists) appear on the timeline.
  - Local Inngest needs `INNGEST_DEV=1`, because v4 defaults to cloud mode.
- **Phase 2 (parser) is done.** Three subagents built it in parallel: extraction + fixtures, skills + dates, NER + embeddings. I integrated the pipeline and endpoints.
  - **Accuracy on 8 labeled synthetic resumes:** name, email, phone, location, experience dates, job titles, companies, years of experience (±0.5) and education are all 100%. Skills F1 is 0.88 with 100% recall; precision looks lower only because the 1,168-skill gazetteer finds real skills the labels don't list. The scanned PDF is flagged `needs_ocr`.
  - **Tests:** 452 parser tests pass (fast suite plus model tests and the accuracy gate). A live run checked startup warm-up (~32 s), API-key auth, 384-d unit vectors from `/embed`, and the SSRF guard on `/parse`.
  - **Runtime cost:** about 1.6 GB RAM with both models loaded, so the parser host needs at least 2 GB. GLiNER takes about 1.5–6 s per resume on CPU.
  - **What changed from the plan:** resumes are downloaded only over https from allow-listed hosts, with a size cap and PDF check. The embedded profile text leaves out name and contact details. Python 3.14 locally, 3.12 in Docker.
  - **Known limits:** three-column layouts, scanned PDFs (no OCR yet), and all-caps skill names ("REACT"). The labeled set is synthetic, so check accuracy on real resumes in Phase 4.
- **Phase 1 verified:** tsc, eslint, 4 Vitest database tests (migrations, HNSW index, cosine ranking order, tenant dedupe, unique application), 5 parser pytest tests, and a live smoke test: `/api/health` reported the database and parser ok, a `swarm/ping` event made the heartbeat run Completed in the Inngest dev server, and `/jobs` redirected to sign-in.

## Key architecture decisions
| Concern | Choice | Why |
|---|---|---|
| Layout | Monorepo: `apps/web` (Next.js) + `services/parser` (Python) | spaCy/GLiNER and embedding models are too heavy for Vercel functions |
| Parser host | FastAPI in Docker on Railway/Render/Fly | Persistent process keeps models loaded in memory |
| DB | Neon Postgres + `pgvector` (Vercel integration) | Serverless-friendly; HNSW index |
| ORM | Drizzle (`vector()` column type) | First-class pgvector support |
| File storage | Vercel Blob (resume PDFs) | Native to Vercel |
| Orchestration ("swarm") | Inngest durable functions, one function per agent, chained by events | Retries and step timeouts beat Vercel's function limits; `sleepUntil` handles reminders |
| Embeddings | `BAAI/bge-small-en-v1.5` (384-d) via sentence-transformers inside the parser service | Free, local; no extra API key |
| LLM | `claude-opus-5-5` via `@anthropic-ai/sdk` `messages.parse` + Zod | Structured `{subject, body}` output |
| Auth/tenancy | Clerk + Clerk Organizations; `org_id` on every table | Multi-recruiter SaaS |
| Calendar auth | Recruiter's Google OAuth via Clerk social connection (calendar scope); token fetched server-side from Clerk | No separate OAuth flow to build |

Parser service is **stateless**: it returns JSON plus embeddings. Only Next.js/Inngest writes to the DB, so the DB has a single owner.

## Repo structure
```
recruiting-swarm/
  apps/web/                      Next.js 14 App Router
    app/(dashboard)/jobs/[jobId]/page.tsx     kanban board
    app/(dashboard)/jobs/new/page.tsx         create JD
    app/(dashboard)/candidates/[id]/page.tsx  profile + timeline
    app/book/[token]/page.tsx                 PUBLIC candidate slot picker
    app/api/inngest/route.ts                  Inngest serve endpoint
    app/api/upload/route.ts                   resume upload -> Blob -> event
    app/api/webhooks/sendgrid/route.ts        delivery/open events
    lib/db/schema.ts, lib/db/index.ts         Drizzle
    lib/agents/{parse,score,outreach,schedule,remind}.ts   Inngest functions
    lib/claude.ts, lib/sendgrid.ts, lib/gcal.ts, lib/parser-client.ts
    middleware.ts                             Clerk (exclude /book, /api/inngest, webhooks)
  services/parser/
    app/main.py          FastAPI: POST /parse, POST /embed, GET /health
    app/extract.py       PDF -> text (PyMuPDF; pdfplumber fallback)
    app/ner.py           GLiNER + spaCy EntityRuler skills gazetteer
    app/normalize.py     dates -> years of experience, skill canonicalisation
    app/embed.py         bge-small, normalized vectors
    data/skills.jsonl    skills gazetteer (~1–2k skills + aliases)
    tests/               pytest + fixtures/*.pdf with labeled expected JSON
    Dockerfile
  docker-compose.yml     local Postgres(pgvector) + parser
```

## Data model (`apps/web/lib/db/schema.ts`)
- `jobs`: id, org_id, title, description, required_skills text[], nice_skills text[], embedding vector(384), status, created_by
- `candidates`: id, org_id, name, email, phone, location, skills text[], experience jsonb `[{title, company, start, end}]`, education jsonb, total_years numeric, summary_text, resume_url, raw_text, embedding vector(384), parse_confidence
- `applications`: id, job_id, candidate_id, **stage** enum (`NEW, PARSED, SCORED, SHORTLISTED, OUTREACH_DRAFTED, OUTREACH_SENT, SCHEDULED, INTERVIEWED, NO_SHOW, REJECTED`), fit_score real, matched_skills, missing_skills, reject_reason, unique(job_id, candidate_id)
- `outreach_emails`: id, application_id, subject, body, status (`draft|approved|sent|failed`), model, sendgrid_message_id, approved_by, sent_at
- `booking_links`: token (random 32B), application_id, expires_at, used_at
- `offered_slots`: id, application_id, start, end, status (`offered|booked|expired`)
- `interviews`: id, application_id, google_event_id, meet_url, start, end, attended bool null
- `pipeline_events`: id, application_id, type, actor (`agent:<name>|user:<id>|candidate`), payload jsonb, created_at. This feeds the timeline and the audit trail.
- Migration: `CREATE EXTENSION vector;` plus HNSW index `USING hnsw (embedding vector_cosine_ops)` on candidates.

## The swarm: agents as Inngest functions
Each agent consumes one event, does its work, writes `pipeline_events`, and emits the next event.

1. **Parser agent** (`resume/uploaded`): POST the Blob URL to parser `/parse`, which returns `{name, email, phone, skills[], experience[], education[], total_years, summary_text, embedding}`. Upsert the candidate (dedupe on org+email), set stage `PARSED`, emit `candidate/parsed`.
   - `ner.py`: GLiNER (`urchade/gliner_medium-v2.1`) zero-shot labels: person, email, phone, job title, organization, degree, university, date, skill. A spaCy `EntityRuler` over `skills.jsonl` boosts skill recall. Email and phone come from regex. Experience blocks are segmented by section headings, and total_years comes from merged date ranges.
   - `summary_text`: a canonical profile string ("Skills: … Roles: … Education: …"). This string is what gets embedded, not the raw resume noise.
2. **Scoring agent** (`candidate/parsed`, and `job/created` for back-fill): `fit = 1 - (c.embedding <=> j.embedding)` in SQL, rescaled to 0–100 for display. It also computes matched/missing required skills by set overlap, used for explanation and as a recruiter filter, and sets stage `SCORED`. Optional auto-shortlist threshold per job (e.g. ≥75).
3. **Outreach agent** (`application/shortlisted`, triggered by the recruiter moving the card or clicking Approve): calls Claude, saves a `draft`, sets stage `OUTREACH_DRAFTED`. **It does not send.** A human must approve first.
4. **Send step** (`outreach/approved`): SendGrid sends the approved body plus the booking link, then sets stage `OUTREACH_SENT`. Before sending, the scheduler sub-step computes offered slots.
5. **Scheduler agent** (`booking/selected` from the public page): re-checks free/busy for the chosen slot, then `events.insert` with the candidate as attendee, a Meet link, and `sendUpdates: "all"`. It saves the `interviews` row, sets stage `SCHEDULED`, and expires the other slots.
6. **Reminder agent** (`interview/scheduled`): `step.sleepUntil(start - 24h)`, then a reminder email; `sleepUntil(start - 1h)`, then a second reminder. This is the main show-up lever.

## Claude outreach (`apps/web/lib/claude.ts`)
- `client.messages.parse({ model: "claude-opus-5-5", max_tokens: 4000, output_config: { effort: "low", format: zodOutputFormat(OutreachSchema) }, ... })`
- `OutreachSchema = z.object({ subject: z.string(), body: z.string(), personalization_points: z.array(z.string()) })`. The dashboard shows `personalization_points` so the recruiter can see why the email is tailored.
- Prompt order keeps the cache prefix stable: **system** (org voice, rules: no fabricated facts, under 150 words, one clear call to action, a `{{BOOKING_LINK}}` placeholder) → **JD block** with `cache_control: ephemeral` → **candidate profile JSON** last. The placeholder is filled at send time, so the draft never contains a live token.
- Check `stop_reason === "refusal"` before reading `parsed_output`, and guard against `parsed_output` being null. Enable server-side fallbacks (`fallbacks: "default"` + beta `server-side-fallback-2026-07-01`, via `client.beta.messages`).
- The recruiter can edit subject/body in the preview, and "Regenerate" re-calls with an optional tone hint.

## Google Calendar (`apps/web/lib/gcal.ts`, `googleapis`)
- Token: `clerkClient.users.getUserOauthAccessToken(recruiterId, <google provider id>)`. Check the provider id string against the installed Clerk version. Request the scope `https://www.googleapis.com/auth/calendar.events` + `calendar.freebusy` in the Clerk dashboard.
- `freebusy.query` over the next 5 business days, within working hours set per recruiter (default 10:00–17:00, recruiter's timezone). Produce 30-minute slots and offer 5 spread across days. Store them in `offered_slots`.
- `/book/[token]`: a public page that validates the token and its expiry, shows slots in the candidate's local timezone, and on submit emits `booking/selected`. If the slot is no longer free, it shows refreshed slots.

## Dashboard (Next.js 14 + Clerk + shadcn/ui + dnd-kit)
- **Jobs list / create JD**: saving a job calls parser `/embed` for the JD and back-fills scores for existing candidates.
- **Kanban per job**: columns = stages. Each card shows name, fit-score badge, top matched skills, and last activity. Dragging to Shortlisted triggers outreach; Reject asks for a reason. Server actions plus optimistic updates; the board refreshes by polling every 5s (no realtime infrastructure needed).
- **Candidate drawer**: parsed fields (editable to fix NER mistakes), resume PDF viewer, matched/missing skills, a timeline from `pipeline_events`, an **email preview/edit/approve/send** panel, and interview details with an attended/no-show toggle.
- **Bulk upload**: drag in many PDFs, each becomes a Blob upload plus a `resume/uploaded` event.
- **Metrics strip**: time to first outreach, booking rate, show-up rate (attended / scheduled). This shows the 40% claim with real numbers.

## Build order (each phase ends demo-able)
1. **Scaffold**: monorepo, docker-compose (pgvector + parser), Next.js + Clerk + Drizzle migrations, Inngest dev server.
2. **Parser service**: extract → NER → normalize → embed, with pytest on 8–10 labeled sample resumes. Dockerize it.
3. **Jobs + scoring**: JD create/embed, scoring agent, ranked candidate list.
4. **Kanban dashboard**: board, drawer, approve/reject, upload flow end to end up to `SCORED`.
5. **Outreach**: Claude drafting, preview/edit, SendGrid send (sandbox mode in dev), event webhook.
6. **Calendar**: Clerk Google connection, slot generation, `/book/[token]`, event creation, reminders.
7. **Deploy + polish**: parser to Railway, web to Vercel (Neon + Blob + Inngest integrations), seed demo org/jobs/resumes, README with architecture diagram and metrics.

## Skills / AI harness
Skills were imported from `Downloads/private-skills` into `.claude/skills/` (23 skills). The list below shows which ones to load in each phase.

| Phase | Skills to load |
|---|---|
| All phases | `parallel-phase-shipping` (phase gates: implement → test → commit → CI → deploy → E2E; needs a git remote before the push/deploy gates apply), `ws-full-stack-orchestration`, `systematic-debugging` (on any failure), `docs-implementation-sync` (docs updated in the same change) |
| 1 Scaffold | `clerk-setup`, `clerk-nextjs-patterns` (middleware: public `/book`, `/api/inngest`, webhooks), `clerk-orgs` (org_id tenancy), `postgres-best-practices`, `ws-database-migrations` |
| 2 Parser | `python-assistant` (FastAPI/pytest code + tests), `ws-unit-testing`, `ws-tdd-workflows` (labeled-fixture tests first) |
| 3 Scoring | `postgres-best-practices` (HNSW index, pgvector queries), `ws-agent-orchestration` (agent/event contracts) |
| 4 Dashboard | `nextjs-app-router-patterns`, `hrms-forms` (RHF + Zod forms for JD and email edit), `clerk-nextjs-patterns` (server actions with auth) |
| 5 Outreach | built-in `claude-api` (Opus 5.5, `messages.parse`, caching, refusal fallbacks), `harden-webhook-endpoint` (SendGrid event webhook), `ws-backend-api-security` |
| 6 Calendar | `clerk-backend-api` (Google OAuth token via Clerk), `wcag-audit-patterns` (public `/book/[token]` page), `harden-webhook-endpoint` |
| 7 Deploy | `deploy-vercel`, `setting-up-ci`, `archify` (README architecture diagram), `clerk-webhooks` (org deletion cleanup, optional) |

Built-in skills available as well: `code-review` / `simplify` after each phase, `security-review` before deploy, `run` to launch the app.

Not imported, on purpose:
- **Product-specific skills** that hard-code another codebase's paths and conventions: the DropFlow, AyushOS and ComplianceForge variants of shadcn, testing and Playwright, and the `hrms-intelliforge` pack (FastAPI/SQLAlchemy/LiveKit architecture). They would send the agent to files that don't exist here.
- **The library's older `claude-api` copy**: it would shadow the newer built-in one.
- **Marketing/SEO skills and the other project packs.**

## Environment variables
`DATABASE_URL`, `CLERK_SECRET_KEY`, `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `ANTHROPIC_API_KEY`, `SENDGRID_API_KEY`, `SENDGRID_FROM`, `SENDGRID_WEBHOOK_KEY`, `PARSER_URL`, `PARSER_API_KEY` (shared secret header), `BLOB_READ_WRITE_TOKEN`, `INNGEST_EVENT_KEY`, `INNGEST_SIGNING_KEY`, `APP_URL`.

## Risks / notes
- NER quality on varied resume layouts: section-aware segmentation plus a recruiter edit UI; store `parse_confidence` and flag low scores.
- Pure cosine can over-reward keyword-stuffed resumes, so matched/missing skills are always shown next to the score.
- Bias/compliance: the score is decision support only, a human approves every outreach and rejection, and the audit log covers every action.
- Scanned (image-only) PDFs: detect empty text and mark the candidate "needs OCR" (optional `pytesseract` later).

## Verification
- **Parser**: `pytest services/parser` checks field-level precision/recall on labeled fixtures (target: email/name ≈100%, skills F1 ≥0.8). `curl -F file=@sample.pdf :8000/parse`.
- **Scoring sanity**: seed one backend JD with 3 resumes (strong backend, frontend, unrelated). The ranking must come out in that order.
- **Outreach**: unit test with a mocked Anthropic client for schema parsing and refusal handling. One live call on a sample profile, checking that `usage.cache_read_input_tokens > 0` on the second candidate for the same JD.
- **Calendar**: against a test Google account, generate slots, book via `/book/[token]`, and confirm the event and invite appear and the stage becomes `SCHEDULED`.
- **E2E (Playwright, local with Inngest dev server)**: upload PDF → card reaches `SCORED` → drag to Shortlisted → draft appears → approve/send (SendGrid sandbox) → open booking link → pick slot → card in `SCHEDULED` → timeline shows every agent step.
- **Deployed smoke test**: repeat the E2E happy path on the Vercel preview URL.
