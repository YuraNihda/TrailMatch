import { useInfiniteQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { request } from "../api/client";
import type { Page } from "../api/types";
import { REGIONS } from "../shared/regions";
import { btnGhost, btnPrimary, container, fieldCls, labelCls } from "../shared/styles";
import {
  CardGrid,
  CardSkeletons,
  ChevronRight,
  GridIcon,
  HikerIcon,
  LakeIcon,
  LiftIcon,
  MountainIcon,
  Notice,
  QuizCta,
  SlidersIcon,
  TentIcon,
  TourCard,
} from "../shared/tm";

const FILTER_KEYS = ["region", "difficulty", "date_from", "date_to", "price_min", "price_max"] as const;
const CAT_ICONS = [HikerIcon, MountainIcon, LiftIcon, TentIcon, LakeIcon];

export function CatalogPage() {
  const [params, setParams] = useSearchParams();
  const [open, setOpen] = useState(false);
  const chipsRef = useRef<HTMLDivElement>(null);

  const filters = Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? ""])) as Record<(typeof FILTER_KEYS)[number], string>;
  const activeCount = FILTER_KEYS.filter((k) => k !== "region" && filters[k]).length;

  const q = useInfiniteQuery({
    queryKey: ["departures", filters],
    initialPageParam: 1,
    queryFn: ({ pageParam }) => request<Page>("/departures", { query: { ...filters, page: pageParam, page_size: 9 } }),
    getNextPageParam: (p) => (p.page * p.page_size < p.total ? p.page + 1 : undefined),
  });
  const items = q.data?.pages.flatMap((p) => p.items) ?? [];
  const total = q.data?.pages[0]?.total;

  function setRegion(region: string) {
    const next = new URLSearchParams(params);
    if (region) next.set("region", region);
    else next.delete("region");
    setParams(next);
  }

  function apply(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const next = new URLSearchParams();
    for (const k of FILTER_KEYS) {
      const v = String(fd.get(k) ?? "").trim();
      if (v) next.set(k, v);
    }
    if (!next.get("region") && params.get("region")) next.set("region", params.get("region")!);
    setParams(next);
    setOpen(false);
  }

  function reset() {
    setParams(new URLSearchParams());
    setOpen(false);
  }

  const cats = [{ label: "Усі", value: "" }, ...REGIONS.map((r) => ({ label: r, value: r }))];

  return (
    <div className="overflow-x-clip bg-white">
      {/* Категорії + Фільтри */}
      <section className="pt-4">
        <div className={container + " flex items-center gap-3 py-3"}>
          <div ref={chipsRef} className="no-scrollbar flex flex-1 items-start gap-2 overflow-x-auto scroll-smooth sm:gap-5" role="tablist" aria-label="Регіони">
            {cats.map((c, i) => {
              const active = filters.region === c.value;
              const Icon = c.value ? CAT_ICONS[i % CAT_ICONS.length] : GridIcon;
              return (
                <button
                  key={c.label}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setRegion(c.value)}
                  className={
                    "group flex w-[84px] shrink-0 flex-col items-center gap-1.5 border-b-2 px-1 pb-2 pt-1 text-[11px] transition " +
                    "focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40 " +
                    (active ? "border-navy font-semibold text-navy" : "border-transparent text-zinc-500 hover:text-ink")
                  }
                >
                  <span className={active ? "text-navy" : "text-ink/80 group-hover:text-ink"}><Icon /></span>
                  <span className="w-full truncate text-center">{c.label}</span>
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={() => chipsRef.current?.scrollBy({ left: 300 })}
            aria-label="Прокрутити категорії"
            className="hidden h-7 w-7 shrink-0 items-center justify-center rounded-full border border-ink text-ink transition hover:bg-mist sm:flex"
          >
            <ChevronRight size={14} />
          </button>

          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-zinc-300 bg-white px-4 py-3 text-xs font-semibold text-ink shadow-soft transition hover:border-navy"
          >
            <SlidersIcon />
            Фільтри
            {activeCount > 0 && (
              <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-navy px-1.5 text-[11px] font-bold text-white">{activeCount}</span>
            )}
          </button>
        </div>

        {open && (
          <div className={container + " pb-2"}>
            <form key={params.toString()} onSubmit={apply} className="grid gap-4 rounded-2xl border border-zinc-500/70 bg-white p-5 sm:grid-cols-2 lg:grid-cols-3">
              <label className={labelCls}>
                Регіон
                <input name="region" maxLength={80} defaultValue={filters.region} placeholder="Наприклад, Чорногора" className={fieldCls} />
              </label>
              <label className={labelCls}>
                Складність
                <select name="difficulty" defaultValue={filters.difficulty} className={fieldCls}>
                  <option value="">Будь-яка</option>
                  <option value="easy">Легка</option>
                  <option value="moderate">Середня</option>
                  <option value="hard">Висока</option>
                </select>
              </label>
              <span className="hidden lg:block" />
              <label className={labelCls}>
                Дата від
                <input type="date" name="date_from" defaultValue={filters.date_from} className={fieldCls} />
              </label>
              <label className={labelCls}>
                Дата до
                <input type="date" name="date_to" defaultValue={filters.date_to} className={fieldCls} />
              </label>
              <span className="hidden lg:block" />
              <label className={labelCls}>
                Ціна від, ₴
                <input type="number" min={0} name="price_min" defaultValue={filters.price_min} className={fieldCls} />
              </label>
              <label className={labelCls}>
                Ціна до, ₴
                <input type="number" min={0} name="price_max" defaultValue={filters.price_max} className={fieldCls} />
              </label>
              <div className="flex items-end gap-3">
                <button type="submit" className={btnPrimary("md") + " flex-1"}>Застосувати</button>
                <button type="button" onClick={reset} className={btnGhost("md")}>Скинути</button>
              </div>
            </form>
          </div>
        )}
      </section>

      {/* Каталог */}
      <section className="pb-12 pt-10 sm:pb-16 sm:pt-12">
        <div className={container}>
          {(filters.region || typeof total === "number") && (
            <div className="mb-6 flex items-end justify-between gap-4">
              <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">{filters.region || "Усі тури"}</h1>
              {typeof total === "number" && <p className="text-sm text-zinc-600">Знайдено: {total}</p>}
            </div>
          )}

          {q.isPending && <CardSkeletons n={6} />}

          {q.isError && (
            <Notice action={<button type="button" onClick={() => q.refetch()} className={btnPrimary("md")}>Спробувати ще раз</button>}>
              Не вдалося завантажити тури. Перевірте з'єднання та спробуйте ще раз.
            </Notice>
          )}

          {q.isSuccess && items.length === 0 && (
            <Notice action={<button type="button" onClick={reset} className={btnGhost("md")}>Скинути фільтри</button>}>
              За цими фільтрами турів немає. Спробуйте змінити умови.
            </Notice>
          )}

          {items.length > 0 && (
            <CardGrid>
              {items.map((c) => <TourCard key={c.departure_id} c={c} />)}
            </CardGrid>
          )}

          {q.hasNextPage && (
            <div className="mt-10 text-center">
              <button type="button" className={btnPrimary("md")} disabled={q.isFetchingNextPage} onClick={() => q.fetchNextPage()}>
                {q.isFetchingNextPage ? "Завантаження…" : "Завантажити більше"}
              </button>
            </div>
          )}
        </div>
      </section>

      <QuizCta tone="olive" />
    </div>
  );
}
