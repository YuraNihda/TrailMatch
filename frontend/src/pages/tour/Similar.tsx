import { useQuery } from "@tanstack/react-query";
import { request } from "../../api/client";
import type { Recommendations } from "../../api/types";
import { container } from "../../shared/styles";
import { CardGrid, SectionHead, TourCard } from "../../shared/tm";

export function Similar({ tourId }: { tourId: number }) {
  // ML-backed: any failure (501/503) just hides the block; the rest of the page is unaffected.
  const q = useQuery({
    queryKey: ["similar", tourId],
    queryFn: () => request<Recommendations>(`/tours/${tourId}/similar`),
    retry: false,
  });
  if (!q.data || q.data.items.length === 0) return null;

  return (
    <section className="pb-20 pt-4 sm:pb-28">
      <div className={container}>
        <SectionHead title="Схожі тури" className="mb-8 [&_h2]:text-3xl sm:[&_h2]:text-[36px]" />
        <CardGrid>
          {q.data.items.slice(0, 3).map((i) => <TourCard key={i.card.departure_id} c={i.card} recommended />)}
        </CardGrid>
      </div>
    </section>
  );
}
