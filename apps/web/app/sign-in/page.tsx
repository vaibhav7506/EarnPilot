import { redirect } from "next/navigation";
import { getAdminSession } from "../../src/lib/auth";

export const dynamic = "force-dynamic";

export default async function SignInPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  if (await getAdminSession()) redirect("/overview");
  const { error } = await searchParams;
  return (
    <main className="sign-in-page">
      <section className="sign-in-panel">
        <p>Single-operator access</p>
        <h1>Authenticate with GitHub</h1>
        <span>
          Only the configured immutable GitHub user ID can enter this console. No public
          registration is available.
        </span>
        {error ? (
          <div className="error-state" role="alert">
            <strong>Sign-in failed</strong>
            <span>{error.replaceAll("_", " ")}</span>
          </div>
        ) : null}
        <a className="button button-accent" href="/auth/github">
          Continue with GitHub App
        </a>
        <small>
          The short-lived user token verifies identity and is discarded after sign-in. Provider
          credentials are never sent to the browser.
        </small>
      </section>
    </main>
  );
}
