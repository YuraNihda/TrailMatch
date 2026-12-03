import { messageFor } from "../api/errors";
import type { DepartureCard as Card } from "../api/types";
import { CardGrid as Grid, TourCard } from "./tm";

export const Spinner = () => (
  <div role="status" className="flex items-center justify-center gap-3 py-10 text-sm text-zinc-600">
    <span className="h-5 w-5 animate-spin rounded-full border-2 border-track border-t-navy" aria-hidden="true" />
    Завантаження…
  </div>
);

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800">
      {messageFor(error)}
      {onRetry && <button type="button" className="ml-3 font-semibold underline" onClick={onRetry}>Спробувати ще</button>}
    </div>
  );
}

export const Empty = ({ children }: { children: React.ReactNode }) => (
  <div className="rounded-2xl border border-dashed border-zinc-300 bg-mist p-8 text-center text-sm text-zinc-600">{children}</div>
);

/** Departure card in the TrailMatch design. */
export function DepartureCard({ c, recommended }: { c: Card; recommended?: boolean }) {
  return <TourCard c={c} recommended={recommended} />;
}

export const CardGrid = Grid;
