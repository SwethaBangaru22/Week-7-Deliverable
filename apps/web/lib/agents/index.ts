import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { inngest } from "@/lib/inngest/client";
import { swarmPing } from "@/lib/inngest/events";

/**
 * Phase 1 smoke-test agent: proves the event -> function -> DB loop works.
 * Real agents (parse, score, outreach, schedule, remind) land in later phases,
 * one file each under lib/agents/, and are registered in `functions` below.
 */
export const swarmHeartbeat = inngest.createFunction(
  { id: "swarm-heartbeat", triggers: [swarmPing] },
  async ({ event, step }) => {
    const dbOk = await step.run("check-database", async () => {
      const db = await getDb();
      await db.execute(sql`select 1`);
      return true;
    });
    return { pong: true, requestedBy: event.data.requestedBy, dbOk };
  },
);

export const functions = [swarmHeartbeat];
