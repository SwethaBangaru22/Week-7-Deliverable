import { serve } from "inngest/next";
import { functions } from "@/lib/agents";
import { inngest } from "@/lib/inngest/client";

// Agent steps can run long (PDF parsing, LLM calls); Vercel caps per-request time.
export const maxDuration = 300;

export const { GET, POST, PUT } = serve({ client: inngest, functions });
