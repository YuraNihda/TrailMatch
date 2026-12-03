import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { request } from "../api/client";
import type { Page, Recommendations, Review } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { btnOlive, btnWhite, container } from "../shared/styles";
import {
  ArrowRight,
  CalendarCheckIcon,
  CardGrid,
  CardSkeletons,
  ChevronDown,
  ChevronRight,
  IMG,
  MoreLink,
  PeaksIcon,
  QuizCta,
  QuizIcon,
  ReviewCard,
  SectionHead,
  TornEdge,
  TourCard,
  photoFor,
  shortDate,
} from "../shared/tm";

/* ───────── Static content ───────── */

const FALLBACK_REVIEWS = [
  { id: 1, name: "Анна Коваль", date: "01.11.26", rating: 5, text: "Дуже сподобалася подорож! Неймовірні краєвиди, чудова організація та приємна атмосфера. Обов'язково вирушу з вами в гори ще раз!" },
  { id: 2, name: "Андрій Мельник", date: "18.10.26", rating: 5, text: "Квіз підібрав маршрут точно під мій рівень. Група була чудова, гід — супер. Усе чітко від збору до повернення." },
  { id: 3, name: "Ірина Лисенко", date: "02.10.26", rating: 5, text: "Вперше пішла в похід у горах і не пошкодувала. Дякую за атмосферу та турботу на кожному кроці!" },
];

const STEPS = [
  { title: "Пройдіть короткий квіз", text: "Розкажіть про свої вподобання, досвід походів та бажаний рівень складності.", Icon: QuizIcon },
  { title: "Отримайте рекомендації", text: "Ми підберемо маршрути, які найкраще відповідатимуть Вашим побажанням.", Icon: PeaksIcon },
  { title: "Забронюйте тур", text: "Оберіть зручну дату, забронюйте місце та готуйтеся до нових вражень!", Icon: CalendarCheckIcon },
];

const GUIDES = [
  { name: "Олександр Гончарук", photo: IMG.guides[0] },
  { name: "Марія Коваль", photo: IMG.guides[1] },
  { name: "Вадим Шевчук", photo: IMG.guides[2] },
];

const FAQ = [
  { q: "Як обрати тур, який мені підійде?", a: "Скористайтеся нашим квізом, відповівши на кілька простих запитань про Ваші вподобання, досвід та бажаний рівень складності. На основі відповідей ми запропонуємо відповідні маршрути." },
  { q: "Як забронювати місце в турі?", a: "Відкрийте сторінку туру, оберіть дату виїзду та кількість учасників і натисніть «Забронювати». Місце утримується на час оплати, а оплатити можна в особистому кабінеті." },
  { q: "Що потрібно взяти із собою в похід?", a: "На сторінці кожного туру є чекліст спорядження та перелік потрібних документів. Групове спорядження зазвичай забезпечує гід." },
  { q: "Що відбувається, якщо погода погіршується?", a: "Безпека — понад усе. Гід може змінити маршрут або перенести сходження. Якщо тур скасовано, ми запропонуємо іншу дату або повернемо кошти." },
];

const TILTS = ["-rotate-[5deg] lg:translate-y-6", "rotate-[3deg] lg:-translate-y-2", "-rotate-[3deg] lg:translate-y-2", "rotate-[4deg] lg:translate-y-4"];

/* ───────── Page ───────── */

export function HomePage() {
  const { user } = useAuth();
  const [open, setOpen] = useState<number | null>(0);

  const upcoming = useQuery({
    queryKey: ["home-upcoming"],
    queryFn: () => request<Page>("/departures", { query: { page: 1, page_size: 3 } }),
  });
  // Personal picks for logged-in users with consent, otherwise the popular list.
  const personal = !!user?.personalization_consent;
  const recommended = useQuery({
    queryKey: ["home-recommended", personal],
    queryFn: () => request<Recommendations>(personal ? "/recommendations" : "/tours/popular"),
    retry: false,
  });
  const reviews = useQuery({
    queryKey: ["home-reviews"],
    queryFn: () => request<Review[]>("/reviews", { query: { limit: 3 } }),
  });

  const recCards = (recommended.data?.items ?? []).slice(0, 4).map((i) => i.card);
  // Tilted photo tiles: real recommendations, or the brand photos while there are none.
  const tiles: { tour_id: number; cover_photo: string | null; tour_title: string }[] = recCards.length
    ? recCards.map((c) => ({ tour_id: c.tour_id, cover_photo: c.cover_photo, tour_title: c.tour_title }))
    : IMG.insta.map((src, i) => ({ tour_id: -1 - i, cover_photo: src, tour_title: "" }));
  const reviewCards = reviews.data?.length
    ? reviews.data.map((r) => ({ id: r.id, name: r.author_name, date: shortDate(r.created_at), rating: r.rating, text: r.text }))
    : FALLBACK_REVIEWS;

  return (
    <div className="overflow-x-clip bg-white">
      {/* Hero — slides under the sticky header */}
      <section className="relative isolate -mt-16 flex h-[86vh] min-h-[560px] max-h-[860px] items-end md:-mt-20">
        <img src={IMG.hero} alt="" aria-hidden="true" className="absolute inset-0 -z-10 h-full w-full object-cover object-[center_40%]" />
        <TornEdge side="bottom" />
        <div className={container + " pb-[18%] sm:pb-[12%]"}>
          <h1 className="sr-only">TrailMatch — підбір походів у Карпати</h1>
          <div className="flex flex-wrap gap-4">
            <Link to="/quiz" className={btnOlive() + " shadow-lg"}>Пройти квіз <ArrowRight /></Link>
            <Link to="/tours" className={btnWhite() + " shadow-lg"}>Усі походи</Link>
          </div>
        </div>
      </section>

      {/* Найближчі тури */}
      <section className="py-14 sm:py-20">
        <div className={container}>
          <div className="mb-8 flex items-end justify-between gap-4">
            <h2 className="text-3xl font-bold tracking-tight text-ink sm:text-[52px] sm:leading-none">Найближчі тури</h2>
            <MoreLink to="/tours">Усі походи</MoreLink>
          </div>
          {upcoming.isPending ? (
            <CardSkeletons />
          ) : upcoming.data && upcoming.data.items.length > 0 ? (
            <CardGrid>
              {upcoming.data.items.map((c, i) => <TourCard key={c.departure_id} c={c} recommended={i === 0} />)}
            </CardGrid>
          ) : (
            <p className="rounded-2xl bg-mist p-8 text-center text-sm text-zinc-600">
              Найближчі виїзди скоро з'являться. <Link to="/tours" className="font-semibold text-navy underline">Переглянути каталог</Link>
            </p>
          )}
        </div>
      </section>

      {/* Рекомендовані тури */}
      <section className="pb-16 pt-4 sm:pb-24">
        <div className={container}>
          <SectionHead
            title="Рекомендовані тури"
            text={<>Ми підібрали маршрути відповідно до Ваших вподобань.<br className="hidden sm:block" /> Оберіть свою наступну пригоду в Карпатах!</>}
          />
          <div className="mt-4 text-right">
            <MoreLink to={personal ? "/recommended" : "/tours"}>Переглянути всі</MoreLink>
          </div>
          <div className="mt-8 grid grid-cols-2 gap-5 px-2 lg:grid-cols-4 lg:gap-0 lg:px-6">
            {tiles.map((c, i) => (
              <Link
                key={c.tour_id + "-" + i}
                to={c.tour_id > 0 ? `/tours/${c.tour_id}` : "/tours"}
                className={
                  "group relative aspect-[4/5] overflow-hidden rounded-2xl border-4 border-white bg-mist shadow-card " +
                  "transition duration-300 hover:z-10 hover:rotate-0 hover:scale-[1.04] lg:-mx-2 " +
                  TILTS[i % TILTS.length]
                }
              >
                <img src={photoFor(c.tour_id, c.cover_photo)} alt={c.tour_title} loading="lazy" className="h-full w-full object-cover" />
                {c.tour_title && (
                  <span className="absolute inset-x-0 bottom-0 translate-y-full bg-gradient-to-t from-black/70 to-transparent p-4 pt-10 text-sm font-semibold text-white transition group-hover:translate-y-0">
                    {c.tour_title}
                  </span>
                )}
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Як це працює */}
      <section id="how" className="relative isolate scroll-mt-20 overflow-hidden py-24 text-white sm:py-32">
        <img src={IMG.blur} alt="" aria-hidden="true" className="absolute inset-0 -z-20 h-full w-full scale-110 object-cover" />
        <div className="absolute inset-0 -z-10 bg-black/25" />
        <TornEdge side="top" variant={1} />
        <TornEdge side="bottom" variant={2} />
        <div className={container}>
          <div className="mx-auto max-w-xl text-center">
            <h2 className="text-3xl font-bold tracking-tight drop-shadow sm:text-[52px] sm:leading-tight">Як це працює?</h2>
            <p className="mt-3 text-sm text-white/90 drop-shadow">Усього три прості кроки від вибору маршруту до Вашої наступної подорожі.</p>
          </div>
          <div className="relative mt-14 grid grid-cols-1 gap-12 md:grid-cols-3">
            <svg className="pointer-events-none absolute left-0 top-2 hidden h-24 w-full md:block" viewBox="0 0 1000 80" preserveAspectRatio="none" fill="none" aria-hidden="true">
              <path d="M215 72 C 300 70, 330 18, 435 12" stroke="rgba(255,255,255,0.75)" strokeWidth="1.2" />
              <path d="M565 70 C 660 72, 700 14, 790 10" stroke="rgba(255,255,255,0.75)" strokeWidth="1.2" />
            </svg>
            {STEPS.map(({ title, text, Icon }) => (
              <div key={title} className="relative text-center">
                <div className="mx-auto flex h-[72px] w-[72px] items-center justify-center rounded-2xl border border-white/30 bg-white/20 text-white shadow-lg backdrop-blur-md">
                  <Icon />
                </div>
                <h3 className="mt-6 text-lg font-semibold drop-shadow sm:text-xl">{title}</h3>
                <p className="mx-auto mt-2 max-w-[300px] text-xs leading-relaxed text-white/90 drop-shadow sm:text-[13px]">{text}</p>
              </div>
            ))}
          </div>
          <div className="mt-12 text-center">
            <Link to="/quiz" className={btnWhite()}>Пройти квіз <ArrowRight /></Link>
          </div>
        </div>
      </section>

      {/* Відгуки */}
      <section className="py-14 sm:py-16">
        <div className={container + " grid grid-cols-1 gap-6 md:grid-cols-3 lg:gap-[26px]"}>
          {reviewCards.map((r) => <ReviewCard key={r.id} {...r} />)}
        </div>
      </section>

      {/* Instagram */}
      <section className="py-10 sm:py-14">
        <div className={container}>
          <SectionHead
            title={<>Ми в <span className="text-olive">Instagram</span></>}
            text={<>Слідкуйте за нашими подорожами, переглядайте фото та<br className="hidden sm:block" /> надихайтеся на нові пригоди!</>}
          />
        </div>
        <div className="mt-8 grid grid-cols-2 sm:grid-cols-4">
          {IMG.insta.map((src, i) => (
            <a key={src} href="#" className="group relative block aspect-square overflow-hidden" aria-label={`Фото ${i + 1} в Instagram`}>
              <img src={src} alt="" loading="lazy" className="h-full w-full object-cover transition duration-500 group-hover:scale-110" />
              <span className="absolute inset-0 bg-navy/0 transition group-hover:bg-navy/30" />
            </a>
          ))}
        </div>
        <div className="mt-8 text-center">
          <a href="#" className={btnOlive()}>Підписатися</a>
        </div>
      </section>

      {/* Наші гіди */}
      <section className="py-14 sm:py-20">
        <div className={container}>
          <SectionHead
            title="Наші гіди"
            text="Познайомтеся з нашою командою досвідчених провідників, які допоможуть Вам відкрити красу Карпат та зроблять кожну подорож незабутньою."
          />
          <div className="mt-10 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 lg:gap-[26px]">
            {GUIDES.map((g) => (
              <figure key={g.name} className="group overflow-hidden rounded-2xl bg-navy shadow-card">
                <div className="aspect-[4/3] overflow-hidden">
                  <img src={g.photo} alt={g.name} loading="lazy" className="h-full w-full object-cover transition duration-500 group-hover:scale-105" />
                </div>
                <figcaption className="px-4 py-3 text-center text-white">
                  <span className="block text-lg font-bold">{g.name}</span>
                  <span className="block text-[10px] font-semibold uppercase tracking-[0.12em] text-white/80">Сертифікований гірський гід</span>
                </figcaption>
              </figure>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="scroll-mt-20 py-14 sm:py-20">
        <div className={container}>
          <SectionHead
            title="Часті запитання"
            text="Відповіді на найпоширеніші запитання про наші тури, бронювання та підготовку до походів."
            className="[&_h2]:text-3xl sm:[&_h2]:text-[36px]"
          />
          <div className="mx-auto mt-10 max-w-[990px] space-y-6">
            {FAQ.map((item, i) => {
              const isOpen = open === i;
              return (
                <div key={item.q} className="rounded-2xl border border-zinc-500/70 bg-white">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={`faq-${i}`}
                    onClick={() => setOpen(isOpen ? null : i)}
                    className="flex w-full items-center justify-between gap-4 rounded-2xl px-6 py-7 text-left text-base font-bold text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40 sm:px-14 sm:text-xl"
                  >
                    {item.q}
                    {isOpen ? <ChevronDown size={26} className="shrink-0" /> : <ChevronRight size={26} className="shrink-0" />}
                  </button>
                  {isOpen && (
                    <p id={`faq-${i}`} className="-mt-2 px-6 pb-8 text-sm leading-relaxed text-zinc-600 sm:px-14 sm:pr-28">
                      {item.a}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <QuizCta />
    </div>
  );
}
