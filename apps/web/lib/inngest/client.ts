import { Inngest } from "inngest";

// In dev, run the Inngest dev server (`pnpm dev:inngest` at the repo root); it
// discovers functions at http://localhost:3000/api/inngest. In production,
// INNGEST_EVENT_KEY and INNGEST_SIGNING_KEY come from the Vercel integration.
export const inngest = new Inngest({ id: "recruiting-swarm" });
