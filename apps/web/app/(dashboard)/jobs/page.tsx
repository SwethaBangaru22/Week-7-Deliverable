import { count, desc, eq } from "drizzle-orm";
import { redirect } from "next/navigation";
import { getOrgContext } from "@/lib/auth";
import { getDb } from "@/lib/db";
import { applications, jobs } from "@/lib/db/schema";

export default async function JobsPage() {
  const ctx = await getOrgContext();
  if (!ctx) redirect("/"); // layout renders the org picker; this guards direct data access

  const db = await getDb();
  const rows = await db
    .select({
      id: jobs.id,
      title: jobs.title,
      status: jobs.status,
      createdAt: jobs.createdAt,
      applicants: count(applications.id),
    })
    .from(jobs)
    .leftJoin(applications, eq(applications.jobId, jobs.id))
    .where(eq(jobs.orgId, ctx.orgId))
    .groupBy(jobs.id)
    .orderBy(desc(jobs.createdAt));

  return (
    <section className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Jobs</h1>
          <p className="text-sm text-neutral-500">Each job has its own candidate pipeline.</p>
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-lg border border-dashed border-neutral-300 p-10 text-center dark:border-neutral-700">
          <p className="font-medium">No jobs yet</p>
          <p className="mt-1 text-sm text-neutral-500">
            Creating a job and uploading resumes arrive in phases 3 and 4.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-neutral-200 rounded-lg border border-neutral-200 dark:divide-neutral-800 dark:border-neutral-800">
          {rows.map((job) => (
            <li key={job.id} className="flex items-center justify-between px-4 py-3">
              <div>
                <p className="font-medium">{job.title}</p>
                <p className="text-xs text-neutral-500">
                  {job.status} · created {job.createdAt.toLocaleDateString()}
                </p>
              </div>
              <span className="text-sm text-neutral-600 dark:text-neutral-400">
                {job.applicants} applicant{job.applicants === 1 ? "" : "s"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
