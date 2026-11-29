import { sql } from "drizzle-orm";
import {
  boolean,
  index,
  integer,
  jsonb,
  numeric,
  pgEnum,
  pgTable,
  real,
  text,
  timestamp,
  uniqueIndex,
  uuid,
  vector,
} from "drizzle-orm/pg-core";

/** bge-small-en-v1.5 output size. Must match services/parser/app/embed.py. */
export const EMBEDDING_DIMENSIONS = 384;

const id = () => uuid("id").primaryKey().defaultRandom();
const createdAt = () =>
  timestamp("created_at", { withTimezone: true }).notNull().defaultNow();
const updatedAt = () =>
  timestamp("updated_at", { withTimezone: true })
    .notNull()
    .defaultNow()
    .$onUpdate(() => new Date());

// ---------------------------------------------------------------- enums

export const jobStatus = pgEnum("job_status", ["draft", "open", "closed"]);

export const applicationStage = pgEnum("application_stage", [
  "NEW",
  "PARSED",
  "SCORED",
  "SHORTLISTED",
  "OUTREACH_DRAFTED",
  "OUTREACH_SENT",
  "SCHEDULED",
  "INTERVIEWED",
  "NO_SHOW",
  "REJECTED",
]);

export const outreachStatus = pgEnum("outreach_status", [
  "draft",
  "approved",
  "sent",
  "failed",
]);

export const slotStatus = pgEnum("slot_status", ["offered", "booked", "expired"]);

// ---------------------------------------------------------------- types

export type ExperienceEntry = {
  title: string | null;
  company: string | null;
  start: string | null; // ISO yyyy-mm
  end: string | null; // ISO yyyy-mm, null = present
};

export type EducationEntry = {
  degree: string | null;
  institution: string | null;
  year: string | null;
};

// ---------------------------------------------------------------- tables

/** Every table carries the Clerk organization id (`org_…`) as its tenant key. */
export const jobs = pgTable(
  "jobs",
  {
    id: id(),
    orgId: text("org_id").notNull(),
    title: text("title").notNull(),
    description: text("description").notNull(),
    requiredSkills: text("required_skills").array().notNull().default(sql`'{}'::text[]`),
    niceSkills: text("nice_skills").array().notNull().default(sql`'{}'::text[]`),
    embedding: vector("embedding", { dimensions: EMBEDDING_DIMENSIONS }),
    autoShortlistThreshold: integer("auto_shortlist_threshold"),
    status: jobStatus("status").notNull().default("open"),
    createdBy: text("created_by").notNull(), // Clerk user id
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (t) => [index("jobs_org_status_idx").on(t.orgId, t.status)],
);

export const candidates = pgTable(
  "candidates",
  {
    id: id(),
    orgId: text("org_id").notNull(),
    name: text("name"),
    email: text("email"),
    phone: text("phone"),
    location: text("location"),
    skills: text("skills").array().notNull().default(sql`'{}'::text[]`),
    experience: jsonb("experience").$type<ExperienceEntry[]>().notNull().default([]),
    education: jsonb("education").$type<EducationEntry[]>().notNull().default([]),
    totalYears: numeric("total_years", { precision: 4, scale: 1, mode: "number" }),
    summaryText: text("summary_text"),
    resumeUrl: text("resume_url").notNull(),
    rawText: text("raw_text"),
    embedding: vector("embedding", { dimensions: EMBEDDING_DIMENSIONS }),
    parseConfidence: real("parse_confidence"),
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (t) => [
    // Dedupe re-uploads of the same person within an org.
    uniqueIndex("candidates_org_email_uq")
      .on(t.orgId, sql`lower(${t.email})`)
      .where(sql`${t.email} is not null`),
    index("candidates_org_idx").on(t.orgId),
    index("candidates_embedding_hnsw_idx").using("hnsw", t.embedding.op("vector_cosine_ops")),
  ],
);

export const applications = pgTable(
  "applications",
  {
    id: id(),
    orgId: text("org_id").notNull(),
    jobId: uuid("job_id")
      .notNull()
      .references(() => jobs.id, { onDelete: "cascade" }),
    candidateId: uuid("candidate_id")
      .notNull()
      .references(() => candidates.id, { onDelete: "cascade" }),
    stage: applicationStage("stage").notNull().default("NEW"),
    fitScore: real("fit_score"), // 0–100
    matchedSkills: text("matched_skills").array().notNull().default(sql`'{}'::text[]`),
    missingSkills: text("missing_skills").array().notNull().default(sql`'{}'::text[]`),
    rejectReason: text("reject_reason"),
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (t) => [
    uniqueIndex("applications_job_candidate_uq").on(t.jobId, t.candidateId),
    index("applications_org_job_stage_idx").on(t.orgId, t.jobId, t.stage),
    index("applications_candidate_idx").on(t.candidateId),
  ],
);

export const outreachEmails = pgTable(
  "outreach_emails",
  {
    id: id(),
    applicationId: uuid("application_id")
      .notNull()
      .references(() => applications.id, { onDelete: "cascade" }),
    subject: text("subject").notNull(),
    body: text("body").notNull(), // contains {{BOOKING_LINK}} until send time
    personalizationPoints: text("personalization_points")
      .array()
      .notNull()
      .default(sql`'{}'::text[]`),
    status: outreachStatus("status").notNull().default("draft"),
    model: text("model"),
    sendgridMessageId: text("sendgrid_message_id"),
    approvedBy: text("approved_by"),
    sentAt: timestamp("sent_at", { withTimezone: true }),
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (t) => [
    index("outreach_application_idx").on(t.applicationId),
    index("outreach_sendgrid_msg_idx").on(t.sendgridMessageId),
  ],
);

export const bookingLinks = pgTable(
  "booking_links",
  {
    token: text("token").primaryKey(), // 32 random bytes, base64url
    applicationId: uuid("application_id")
      .notNull()
      .references(() => applications.id, { onDelete: "cascade" }),
    expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
    usedAt: timestamp("used_at", { withTimezone: true }),
    createdAt: createdAt(),
  },
  (t) => [index("booking_links_application_idx").on(t.applicationId)],
);

export const offeredSlots = pgTable(
  "offered_slots",
  {
    id: id(),
    applicationId: uuid("application_id")
      .notNull()
      .references(() => applications.id, { onDelete: "cascade" }),
    startsAt: timestamp("starts_at", { withTimezone: true }).notNull(),
    endsAt: timestamp("ends_at", { withTimezone: true }).notNull(),
    status: slotStatus("status").notNull().default("offered"),
    createdAt: createdAt(),
  },
  (t) => [index("offered_slots_application_status_idx").on(t.applicationId, t.status)],
);

export const interviews = pgTable(
  "interviews",
  {
    id: id(),
    applicationId: uuid("application_id")
      .notNull()
      .references(() => applications.id, { onDelete: "cascade" }),
    recruiterId: text("recruiter_id").notNull(), // Clerk user id whose calendar holds the event
    googleEventId: text("google_event_id"),
    meetUrl: text("meet_url"),
    startsAt: timestamp("starts_at", { withTimezone: true }).notNull(),
    endsAt: timestamp("ends_at", { withTimezone: true }).notNull(),
    attended: boolean("attended"), // null until the recruiter marks it
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (t) => [
    index("interviews_application_idx").on(t.applicationId),
    index("interviews_starts_at_idx").on(t.startsAt),
  ],
);

/** Append-only audit trail; powers the candidate timeline. */
export const pipelineEvents = pgTable(
  "pipeline_events",
  {
    id: id(),
    orgId: text("org_id").notNull(),
    applicationId: uuid("application_id").references(() => applications.id, {
      onDelete: "cascade",
    }),
    candidateId: uuid("candidate_id").references(() => candidates.id, { onDelete: "cascade" }),
    type: text("type").notNull(), // e.g. "parsed", "scored", "outreach.sent"
    actor: text("actor").notNull(), // "agent:<name>" | "user:<clerkId>" | "candidate"
    payload: jsonb("payload").$type<Record<string, unknown>>().notNull().default({}),
    createdAt: createdAt(),
  },
  (t) => [
    index("pipeline_events_application_created_idx").on(t.applicationId, t.createdAt),
    index("pipeline_events_candidate_created_idx").on(t.candidateId, t.createdAt),
    index("pipeline_events_org_created_idx").on(t.orgId, t.createdAt),
  ],
);

export type Job = typeof jobs.$inferSelect;
export type NewJob = typeof jobs.$inferInsert;
export type Candidate = typeof candidates.$inferSelect;
export type NewCandidate = typeof candidates.$inferInsert;
export type Application = typeof applications.$inferSelect;
export type ApplicationStage = (typeof applicationStage.enumValues)[number];
export type OutreachEmail = typeof outreachEmails.$inferSelect;
export type Interview = typeof interviews.$inferSelect;
export type PipelineEvent = typeof pipelineEvents.$inferSelect;
