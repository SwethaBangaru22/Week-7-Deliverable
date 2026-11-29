import { cosineDistance, desc, eq, sql } from "drizzle-orm";
import { beforeAll, describe, expect, it } from "vitest";
import { createPgliteDb, type DB } from "@/lib/db";
import { applications, candidates, EMBEDDING_DIMENSIONS, jobs } from "@/lib/db/schema";

/** Unit vector pointing mostly along `axis`, with a little weight on `axis + 1`. */
function vec(axis: number, spill = 0): number[] {
  const v = new Array<number>(EMBEDDING_DIMENSIONS).fill(0);
  v[axis] = 1;
  v[axis + 1] = spill;
  const norm = Math.hypot(1, spill);
  return v.map((x) => x / norm);
}

const ORG = "org_test";
let db: DB;

beforeAll(async () => {
  db = await createPgliteDb("memory://"); // runs drizzle/ migrations, incl. CREATE EXTENSION vector
});

describe("schema + migrations (PGlite)", () => {
  it("creates the HNSW cosine index on candidate embeddings", async () => {
    const res = await db.execute(
      sql`select indexdef from pg_indexes where indexname = 'candidates_embedding_hnsw_idx'`,
    );
    const rows = (res as unknown as { rows: { indexdef: string }[] }).rows;
    expect(rows[0]?.indexdef).toMatch(/USING hnsw .*vector_cosine_ops/);
  });

  it("ranks candidates by cosine similarity to the JD embedding", async () => {
    const [job] = await db
      .insert(jobs)
      .values({
        orgId: ORG,
        title: "Backend Engineer",
        description: "Python, Postgres, distributed systems",
        requiredSkills: ["python", "postgres"],
        embedding: vec(0),
        createdBy: "user_test",
      })
      .returning();

    await db.insert(candidates).values([
      { orgId: ORG, name: "Strong backend", email: "a@x.dev", resumeUrl: "blob://a", embedding: vec(0, 0.1) },
      { orgId: ORG, name: "Frontend", email: "b@x.dev", resumeUrl: "blob://b", embedding: vec(0, 1.5) },
      { orgId: ORG, name: "Unrelated", email: "c@x.dev", resumeUrl: "blob://c", embedding: vec(200) },
    ]);

    // fit = 1 - cosine distance, rescaled to 0–100 (same formula the scoring agent will use)
    const fit = sql<number>`round(((1 - (${cosineDistance(candidates.embedding, job.embedding!)})) * 100)::numeric, 1)`;
    const ranked = await db
      .select({ name: candidates.name, fit })
      .from(candidates)
      .where(eq(candidates.orgId, ORG))
      .orderBy(desc(fit));

    expect(ranked.map((r) => r.name)).toEqual(["Strong backend", "Frontend", "Unrelated"]);
    expect(Number(ranked[0].fit)).toBeGreaterThan(99);
    expect(Number(ranked[2].fit)).toBe(0);
  });

  it("dedupes candidates per org on case-insensitive email", async () => {
    await expect(
      db.insert(candidates).values({ orgId: ORG, email: "A@X.dev", resumeUrl: "blob://dup" }),
    ).rejects.toThrow();
    // same email in another org is a different tenant, so it is allowed
    await db.insert(candidates).values({ orgId: "org_other", email: "a@x.dev", resumeUrl: "blob://ok" });
  });

  it("enforces one application per (job, candidate) and defaults stage to NEW", async () => {
    const [job] = await db.select().from(jobs).limit(1);
    const [cand] = await db.select().from(candidates).where(eq(candidates.email, "a@x.dev")).limit(1);
    const [app] = await db
      .insert(applications)
      .values({ orgId: ORG, jobId: job.id, candidateId: cand.id })
      .returning();
    expect(app.stage).toBe("NEW");
    await expect(
      db.insert(applications).values({ orgId: ORG, jobId: job.id, candidateId: cand.id }),
    ).rejects.toThrow();
  });
});
