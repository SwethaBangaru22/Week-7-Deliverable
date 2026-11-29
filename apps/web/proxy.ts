import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

// Protected-first: the recruiter dashboard is private by default. Public routes:
//   /book/*          candidate slot picker (authorised by its booking token)
//   /api/inngest     Inngest calls in; requests are signed with INNGEST_SIGNING_KEY
//   /api/webhooks/*  SendGrid etc.; each handler verifies the provider signature
//   /api/health      liveness probe, returns no data
const isPublicRoute = createRouteMatcher([
  "/",
  "/sign-in(.*)",
  "/sign-up(.*)",
  "/book(.*)",
  "/api/inngest(.*)",
  "/api/webhooks(.*)",
  "/api/health",
]);

export default clerkMiddleware(async (auth, req) => {
  if (!isPublicRoute(req)) await auth.protect();
});

export const config = {
  matcher: [
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
  ],
};
