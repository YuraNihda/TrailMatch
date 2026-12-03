import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { request } from "../api/client";
import { ApiError, messageFor } from "../api/errors";
import type { TourDetail } from "../api/types";
import { PageShell } from "../shared/blocks";
import { btnPrimary, container, eyebrow } from "../shared/styles";
import { Avatar, IMG, Notice, daysLabel } from "../shared/tm";
import { BookingWidget } from "./tour/BookingWidget";
import { Gallery } from "./tour/Gallery";
import { InfoList } from "./tour/InfoList";
import { Program } from "./tour/Program";
import { Reviews } from "./tour/Reviews";
import { Similar } from "./tour/Similar";

function Loading() {
  return (
    <div className="-mt-16 animate-pulse md:-mt-20" aria-busy="true" aria-label="Завантаження">
      <div className="h-[70vh] min-h-[480px] bg-mist" />
      <div className={container + " space-y-4 py-12"}>
        <div className="h-8 w-1/2 rounded-full bg-mist" />
        <div className="h-4 w-1/3 rounded-full bg-mist" />
      </div>
    </div>
  );
}

export function TourPage() {
  const id = Number(useParams().id);
  const tour = useQuery({
    queryKey: ["tour", id],
    queryFn: () => request<TourDetail>(`/tours/${id}`),
    enabled: Number.isInteger(id),
  });

  if (!Number.isInteger(id)) {
    return (
      <PageShell>
        <Notice action={<Link to="/tours" className={btnPrimary("md")}>До каталогу</Link>}>Некоректне посилання.</Notice>
      </PageShell>
    );
  }
  if (tour.isPending) return <Loading />;
  if (tour.isError) {
    const notFound = tour.error instanceof ApiError && tour.error.status === 404;
    return (
      <PageShell>
        <Notice
          action={
            notFound ? (
              <Link to="/tours" className={btnPrimary("md")}>До каталогу</Link>
            ) : (
              <button type="button" onClick={() => tour.refetch()} className={btnPrimary("md")}>Спробувати ще раз</button>
            )
          }
        >
          {notFound ? "Тур не знайдено або він більше недоступний." : messageFor(tour.error)}
        </Notice>
      </PageShell>
    );
  }

  const t = tour.data;
  const guide = t.departures.find((d) => d.guide)?.guide ?? null;
  const dep = t.departures.find((d) => d.seats_left > 0) ?? t.departures[0];

  const stats: [string, string][] = [
    [t.region, "Регіон"],
    [daysLabel(t.duration_days), "Тривалість"],
    ...(t.max_altitude_m != null ? [[`${t.max_altitude_m}м`, "Висота"] as [string, string]] : []),
    ...(t.distance_km != null ? [[`${t.distance_km}км`, "Відстань"] as [string, string]] : []),
    ...(t.elevation_gain_m != null && t.max_altitude_m == null ? [[`${t.elevation_gain_m}м`, "Набір висоти"] as [string, string]] : []),
    ...(dep ? [[String(dep.capacity), "Кількість місць"] as [string, string], [String(dep.seats_left), "Вільні місця"] as [string, string]] : []),
  ];

  return (
    <div className="overflow-x-clip bg-white">
      {/* Hero: photo + stats + booking */}
      <section className="relative isolate -mt-16 md:-mt-20">
        <img src={t.photo_urls[0] || IMG.tourHero} alt="" aria-hidden="true" className="absolute inset-0 -z-20 h-full w-full object-cover" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-t from-black/55 via-black/5 to-transparent" />

        <div className={container + " flex min-h-[640px] flex-col justify-end gap-6 pb-8 pt-32 lg:h-[86vh] lg:max-h-[880px] lg:flex-row lg:items-end lg:justify-between"}>
          <div className="min-w-0 text-white lg:flex-1">
            <Link to="/tours" className="text-sm font-semibold text-white/85 drop-shadow hover:text-white">← Усі тури</Link>
            <h1 className="mt-3 max-w-3xl text-3xl font-bold leading-tight tracking-tight drop-shadow-lg sm:text-5xl">{t.title}</h1>
            <dl className="mt-6 inline-grid w-full grid-cols-3 gap-y-3 rounded-2xl bg-olive/95 px-4 py-3 text-center shadow-lg sm:flex sm:w-auto sm:flex-wrap sm:gap-0 sm:px-2">
              {stats.map(([v, k]) => (
                <div key={k} className="min-w-0 px-3 sm:min-w-[100px] sm:px-5">
                  <dd className="truncate text-sm font-bold">{v}</dd>
                  <dt className="truncate text-[10px] text-white/85">{k}</dt>
                </div>
              ))}
            </dl>
          </div>

          <div className="hidden w-[340px] shrink-0 lg:block">
            <BookingWidget tour={t} />
          </div>
        </div>
      </section>

      <div className={container + " mt-6 lg:hidden"}>
        <BookingWidget tour={t} />
      </div>

      {/* Program + side info */}
      <section className="py-12 sm:py-16">
        <div className={container + " grid gap-12 lg:grid-cols-[1fr_380px] lg:gap-14"}>
          <div className="min-w-0">
            {t.description && <p className="mb-10 whitespace-pre-line text-sm leading-relaxed text-zinc-700 sm:text-base">{t.description}</p>}
            <Program program={t.program} />
          </div>

          <aside className="space-y-10">
            {guide && (
              <Link to={`/guides/${guide.id}`} className="flex items-center gap-4 rounded-2xl transition hover:opacity-80">
                <Avatar name={guide.name} src={guide.photo_url} size="h-20 w-20 text-xl" />
                <span className="min-w-0">
                  <span className="block truncate text-lg font-bold text-ink">{guide.name}</span>
                  <span className={eyebrow + " block text-[11px]"}>Сертифікований гірський гід</span>
                </span>
              </Link>
            )}
            <InfoList title="У вартість входить" items={t.included} />
            <InfoList title="Що взяти з собою" items={t.checklist} />
            {t.required_documents && <InfoList title="Потрібні документи" items={t.required_documents.split("\n").filter(Boolean)} />}
          </aside>
        </div>
      </section>

      <Gallery photos={t.photo_urls.slice(1)} title={t.title} />
      <Reviews tourId={t.id} />
      <Similar tourId={t.id} />
    </div>
  );
}
