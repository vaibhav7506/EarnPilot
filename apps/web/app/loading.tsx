import { Skeleton } from "../src/ux/primitives";

export default function Loading() {
  return (
    <main className="route-state">
      <p>Loading verified records</p>
      <h1>Preparing the operator view</h1>
      <Skeleton />
    </main>
  );
}
