"use client";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="route-state">
      <p>Data unavailable</p>
      <h1>The control plane could not complete this view.</h1>
      <span>
        Current values have not been replaced or guessed. Verify API health and authentication, then
        retry.
      </span>
      <button className="button button-accent" type="button" onClick={reset}>
        Retry
      </button>
    </main>
  );
}
