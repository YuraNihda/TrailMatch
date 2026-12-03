import { useQuery } from "@tanstack/react-query";
import { request } from "../../api/client";
import type { Review } from "../../api/types";
import { container } from "../../shared/styles";
import { ReviewCard, SectionHead, shortDate } from "../../shared/tm";

export function Reviews({ tourId }: { tourId: number }) {
  const q = useQuery({ queryKey: ["reviews", tourId], queryFn: () => request<Review[]>(`/tours/${tourId}/reviews`) });

  return (
    <section className="py-14 sm:py-16">
      <div className={container}>
        <SectionHead title="Відгуки" className="mb-8 [&_h2]:text-3xl sm:[&_h2]:text-[36px]" />
        {q.isPending && <p className="text-center text-sm text-zinc-500">Завантаження…</p>}
        {q.isError && (
          <p className="text-center text-sm text-zinc-500">
            Не вдалося завантажити відгуки.{" "}
            <button type="button" onClick={() => q.refetch()} className="font-semibold text-navy underline">Спробувати ще раз</button>
          </p>
        )}
        {q.isSuccess && q.data.length === 0 && <p className="text-center text-sm text-zinc-500">Відгуків ще немає — станьте першим після походу!</p>}
        {q.isSuccess && q.data.length > 0 && (
          <div className="grid gap-6 md:grid-cols-3 lg:gap-[26px]">
            {q.data.map((r) => (
              <ReviewCard key={r.id} name={r.author_name} date={shortDate(r.created_at)} rating={r.rating} text={r.text || "Без тексту"} />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
