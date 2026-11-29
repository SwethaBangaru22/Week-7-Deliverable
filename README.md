# Recruiting Swarm

Agentic hiring pipeline (W07 Portfolio P4):
**resume PDF → NER parse → pgvector fit score → Claude-drafted outreach (recruiter approves) → Google Calendar booking → reminders.**

- Problem brief: [`Problem Statement`](Problem%20Statement)
- Architecture, data model and phases: [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md)

## Status

| Phase | Scope | State |
|---|---|---|
| 1 Scaffold | Monorepo, Next.js + Clerk (orgs), Drizzle schema + migrations, Inngest wiring, parser service shell | ✅ done |
| 2 Parser | PDF extract (2-column aware), GLiNER NER, 1,168-skill gazetteer, date math, bge-small embeddings, SSRF-safe fetch | ✅ done |
| 3 Jobs + scoring | JD create/embed, scoring agent, ranked list | next |
| 4–7 | Kanban dashboard, outreach, calendar, deploy | planned |

## Layout

```
apps/web/            Next.js 16 App Router dashboard + Inngest agents (deploys to Vercel)
  proxy.ts           Clerk auth, protected-first (public: /, sign-in/up, /book, /api/inngest, /api/webhooks, /api/health)
  lib/db/            Drizzle schema (pgvector), driver selection, auto-migrating PGlite for dev
  lib/inngest/       client + typed event catalog (one event per agent hand-off)
  lib/agents/        Inngest functions (Phase 1: swarm-heartbeat smoke test)
  drizzle/           SQL migrations (0000 enables pgvector, 0001 schema + HNSW index)
  tests/             Vitest: migrations, cosine ranking, tenant dedupe, constraints
services/parser/     FastAPI parser/embedder (stateless; deploys as a container)
docker-compose.yml   optional: pgvector Postgres + parser (needs Docker)
```

## Run locally

Prerequisites: Node 20.9+, pnpm 11, Python 3.12+. Docker is optional.

```bash
pnpm install

# Env file first (includes INNGEST_DEV=1), then Clerk fills in temporary
# dev keys with Organizations enabled. No Clerk account is needed.
cp apps/web/.env.example apps/web/.env.local
cd apps/web && npx clerk@latest init --template b2b-saas --no-skills -y && cd ../..

# Parser service
cd services/parser && python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev]" && cd ../..
# (macOS/Linux: .venv/bin/python. The pnpm scripts find the venv on any OS.)

# Three terminals:
pnpm dev            # web on http://localhost:3000
pnpm dev:parser     # parser on http://localhost:8000
pnpm dev:inngest    # Inngest dev server UI on http://localhost:8288
```

**Database.** With no `DATABASE_URL`, the app uses embedded **PGlite + pgvector** in `apps/web/.pglite/` and applies migrations on the first request. Set `DATABASE_URL` to a Neon URL, or to the docker-compose Postgres (`postgres://swarm:swarm@localhost:5432/swarm`) with `pnpm db:migrate`, to use a real server. Only one process can open a PGlite directory at a time.

**Smoke test.**

```bash
curl localhost:3000/api/health      # {"status":"ok","checks":{"database":"ok","parser":"ok"}}
curl -X POST localhost:8288/e/dev -H 'content-type: application/json' \
  -d '{"name":"swarm/ping","data":{"requestedBy":"me"}}'   # run shows Completed in the Inngest UI
```

## Checks

```bash
pnpm typecheck && pnpm lint && pnpm test   # web: tsc, eslint, vitest (PGlite in-memory)
pnpm test:parser                           # parser: pytest (all, incl. model tests ~1 min)
pnpm test:parser -m "not models"           # parser: fast subset, no model weights
node scripts/parser.mjs tests.eval_parser  # per-resume / per-field accuracy report
```

## Versions and deviations from the brief

- **Next.js 16 instead of 14.** Current Clerk (v7) requires Next 15+, and Next 14 is out of support. The App Router concepts are the same. Middleware is called `proxy.ts` in Next 16.
- **`cacheComponents` is off** (`apps/web/next.config.ts`). Every dashboard view is per-org, so leaving it on would force a `<Suspense>` boundary around every `auth()` read for little gain.
- **PGlite for local dev** because Docker isn't required. Neon stays the production database.
