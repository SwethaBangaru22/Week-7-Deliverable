import Link from "next/link";
import { OrganizationList, OrganizationSwitcher, UserButton } from "@clerk/nextjs";
import { getOrgContext } from "@/lib/auth";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const ctx = await getOrgContext();

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="flex items-center justify-between border-b border-neutral-200 px-6 py-3 dark:border-neutral-800">
        <nav className="flex items-center gap-6 text-sm">
          <Link href="/jobs" className="font-semibold">
            Recruiting Swarm
          </Link>
          {ctx && (
            <Link href="/jobs" className="text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-white">
              Jobs
            </Link>
          )}
        </nav>
        <div className="flex items-center gap-4">
          <OrganizationSwitcher
            hidePersonal
            afterCreateOrganizationUrl="/jobs"
            afterSelectOrganizationUrl="/jobs"
          />
          <UserButton />
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
        {ctx ? (
          children
        ) : (
          // Signed in but no active org: every record is tenant-scoped, so pick one first.
          <div className="flex flex-col items-center gap-4 py-12">
            <h1 className="text-xl font-semibold">Choose your recruiting team</h1>
            <OrganizationList
              hidePersonal
              afterCreateOrganizationUrl="/jobs"
              afterSelectOrganizationUrl="/jobs"
            />
          </div>
        )}
      </main>
    </div>
  );
}
