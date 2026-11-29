import "server-only";
import { auth } from "@clerk/nextjs/server";

export type OrgContext = { userId: string; orgId: string; orgRole: string | null };

/**
 * Tenant guard for server components, server actions and route handlers.
 * Every DB query for recruiter data must be scoped by the returned `orgId`.
 * Returns null when signed in without an active organization.
 */
export async function getOrgContext(): Promise<OrgContext | null> {
  const { userId, orgId, orgRole } = await auth();
  if (!userId || !orgId) return null;
  return { userId, orgId, orgRole: orgRole ?? null };
}

/** Like getOrgContext, but throws, for server actions and API routes. */
export async function requireOrgContext(): Promise<OrgContext> {
  const ctx = await getOrgContext();
  if (!ctx) throw new Error("UNAUTHORIZED: an active organization is required");
  return ctx;
}
