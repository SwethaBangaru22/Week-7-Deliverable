import Link from "next/link";
import { Show, SignInButton, SignUpButton } from "@clerk/nextjs";

const steps = [
  ["Parse", "NER extracts name, skills, experience and education from each resume PDF."],
  ["Score", "Candidate and JD embeddings are compared with cosine similarity in pgvector."],
  ["Reach out", "Claude drafts a personalised email; a recruiter approves before it sends."],
  ["Book", "Candidates pick an open Google Calendar slot; reminders cut no-shows."],
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center gap-10 px-6 py-16">
      <div className="space-y-3">
        <p className="text-sm font-medium uppercase tracking-wide text-neutral-500">
          Recruiting Swarm
        </p>
        <h1 className="text-4xl font-semibold tracking-tight">
          From resume to booked interview, with a human approving every step.
        </h1>
      </div>

      <ol className="grid gap-4 sm:grid-cols-2">
        {steps.map(([title, body], i) => (
          <li key={title} className="rounded-lg border border-neutral-200 p-4 dark:border-neutral-800">
            <p className="text-sm text-neutral-500">Step {i + 1}</p>
            <p className="font-medium">{title}</p>
            <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">{body}</p>
          </li>
        ))}
      </ol>

      <div className="flex gap-3">
        <Show when="signed-out">
          <SignInButton>
            <button className="rounded-md bg-neutral-900 px-4 py-2 text-sm font-medium text-white dark:bg-white dark:text-neutral-900">
              Sign in
            </button>
          </SignInButton>
          <SignUpButton>
            <button className="rounded-md border border-neutral-300 px-4 py-2 text-sm font-medium dark:border-neutral-700">
              Create account
            </button>
          </SignUpButton>
        </Show>
        <Show when="signed-in">
          <Link
            href="/jobs"
            className="rounded-md bg-neutral-900 px-4 py-2 text-sm font-medium text-white dark:bg-white dark:text-neutral-900"
          >
            Open dashboard
          </Link>
        </Show>
      </div>
    </main>
  );
}
