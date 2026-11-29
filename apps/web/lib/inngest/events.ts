import { eventType } from "inngest";
import { z } from "zod";

/**
 * Event catalog for the recruiting swarm. Each agent consumes one event and
 * emits the next; see IMPLEMENTATION_PLAN.md "The swarm: agents as Inngest functions".
 *
 *   resume/uploaded -> [parser]   -> candidate/parsed
 *   candidate/parsed, job/created -> [scorer] -> (application SCORED)
 *   application/shortlisted -> [outreach] -> (draft saved; human approves)
 *   outreach/approved -> [sender] -> (email sent with booking link)
 *   booking/selected -> [scheduler] -> interview/scheduled
 *   interview/scheduled -> [reminder]
 */

const orgId = z.string().startsWith("org_");
const uuid = z.uuid();

export const swarmPing = eventType("swarm/ping", {
  schema: z.object({ requestedBy: z.string() }),
});

export const resumeUploaded = eventType("resume/uploaded", {
  schema: z.object({
    orgId,
    blobUrl: z.url(),
    jobId: uuid.optional(), // uploaded straight into a job's pipeline
    uploadedBy: z.string(),
  }),
});

export const candidateParsed = eventType("candidate/parsed", {
  schema: z.object({ orgId, candidateId: uuid, jobId: uuid.optional() }),
});

export const jobCreated = eventType("job/created", {
  schema: z.object({ orgId, jobId: uuid }),
});

export const applicationShortlisted = eventType("application/shortlisted", {
  schema: z.object({ orgId, applicationId: uuid, actor: z.string() }),
});

export const outreachApproved = eventType("outreach/approved", {
  schema: z.object({ orgId, outreachId: uuid, approvedBy: z.string() }),
});

export const bookingSelected = eventType("booking/selected", {
  schema: z.object({ token: z.string().min(32), slotId: uuid }),
});

export const interviewScheduled = eventType("interview/scheduled", {
  schema: z.object({ orgId, interviewId: uuid }),
});
