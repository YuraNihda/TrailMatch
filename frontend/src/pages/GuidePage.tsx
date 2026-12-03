import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { request } from "../api/client";
import type { DepartureCard as Card, Guide } from "../api/types";
import { btnPrimary, container, eyebrow } from "../shared/styles";
import { CardGrid, CardSkeletons, IMG, Notice, SectionHead, TourCard, initials } from "../shared/tm";
import { ErrorBox, Spinner } from "../shared/ui";

export function GuidePage() {
  const id = Number(useParams().id);
  const ok = Number.isInteger(id);
  const g = useQuery({ queryKey: ["guide", id], queryFn: () => request<Guide>(`/guides/${id}`), enabled: ok });
  const d = useQuery({ queryKey: ["guide-deps", id], queryFn: () => request<Card[]>(`/guides/${id}/departures`), enabled: ok });

  if (!ok) {
    return (
      <div className={container + " py-16"}>
        <Notice action={<Link to="/tours" className={btnPrimary("md")}>До каталогу</Link>}>Некоректне посилання.</Notice>
      </div>
    );
  }
  if (g.isPending) return <div className={container + " py-16"}><Spinner /></div>;
  if (g.isError) return <div className={container + " py-16"}><ErrorBox error={g.error} onRetry={() => g.refetch()} /></div>;

  const guide = g.data;
  const facts = [
    guide.experience_years != null ? `${guide.experience_years}+ років досвіду` : null,
    d.data ? `${d.data.length} запланованих походів` : null,
    "Спеціалізація: піші походи, гірські вершини",
  ].filter(Boolean) as string[];

  return (
    <div className="bg-white">
      <section className="py-10 sm:py-14">
        <div className={container + " grid items-center gap-10 md:grid-cols-2 lg:gap-16"}>
          <div className="aspect-[595/575] overflow-hidden rounded-2xl bg-navy shadow-card">
            {guide.photo_url ? (
              <img src={guide.photo_url} alt={guide.name} className="h-full w-full object-cover" />
            ) : (
              <div className="relative h-full w-full">
                <img src={IMG.tourHero} alt="" aria-hidden="true" className="h-full w-full object-cover opacity-60" />
                <span className="absolute inset-0 flex items-center justify-center text-7xl font-bold text-white">{initials(guide.name)}</span>
              </div>
            )}
          </div>
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-ink">{guide.name}</h1>
            <p className={eyebrow + " mt-2 text-sm text-zinc-700"}>Сертифікований гірський гід</p>
            {guide.bio && <p className="mt-4 whitespace-pre-line text-base leading-relaxed text-zinc-600">{guide.bio}</p>}
            <ul className="mt-6 list-disc space-y-0.5 pl-5 text-sm font-bold text-ink">
              {facts.map((f) => <li key={f}>{f}</li>)}
            </ul>
          </div>
        </div>
      </section>

      <section className="pb-20 pt-10">
        <div className={container}>
          <SectionHead title="Тури з цим гідом" className="mb-8 [&_h2]:text-3xl sm:[&_h2]:text-[36px]" />
          {d.isPending && <CardSkeletons />}
          {d.isError && <ErrorBox error={d.error} onRetry={() => d.refetch()} />}
          {d.data?.length === 0 && <Notice>Найближчих турів з цим гідом немає.</Notice>}
          {d.data && d.data.length > 0 && <CardGrid>{d.data.map((c) => <TourCard key={c.departure_id} c={c} />)}</CardGrid>}
        </div>
      </section>
    </div>
  );
}
