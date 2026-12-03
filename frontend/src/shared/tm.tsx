/* Shared building blocks of the TrailMatch design (cards, icons, torn-paper edges, CTA banner). */
import { Link } from "react-router-dom";
import { btnOlive, btnPrimary, container } from "./styles";

/* ───────── Images ───────── */

export const IMG = {
  hero: "/img/hero.jpg",
  blur: "/img/blur-bg.jpg",
  tourHero: "/img/tour-hero.jpg",
  insta: ["/img/insta-1.jpg", "/img/insta-2.jpg", "/img/insta-3.jpg", "/img/insta-4.jpg"],
  guides: ["/img/guide-1.jpg", "/img/guide-2.jpg", "/img/guide-3.jpg"],
};

const FALLBACK_PHOTOS = [IMG.tourHero, IMG.insta[1], IMG.insta[2], IMG.insta[3]];
export const photoFor = (id: number, url?: string | null) => url || FALLBACK_PHOTOS[Math.abs(id) % FALLBACK_PHOTOS.length];

/* ───────── Ukrainian plurals & formatting ───────── */

function plural(n: number, one: string, few: string, many: string) {
  const a = Math.abs(n) % 100;
  const b = a % 10;
  if (a > 10 && a < 20) return many;
  if (b === 1) return one;
  if (b >= 2 && b <= 4) return few;
  return many;
}
export const daysLabel = (n: number) => `${n} ${plural(n, "день", "дні", "днів")}`;
export const seatsLabel = (n: number) => `${n} ${plural(n, "місце", "місця", "місць")}`;
export const peopleLabel = (n: number) => `${n} ${plural(n, "людина", "людини", "людей")}`;

export const LEVEL: Record<string, string> = { easy: "Легка", moderate: "Середня", medium: "Середня", hard: "Висока", difficult: "Висока" };

const dm = (d: Date) => `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}`;
const parse = (iso: string) => new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);

/** "12.06–14.06" — first and last day of a departure. */
export function dateRange(startIso: string, days: number) {
  const s = parse(startIso);
  if (Number.isNaN(s.getTime())) return startIso;
  const e = new Date(s);
  e.setDate(s.getDate() + Math.max(days, 1) - 1);
  return days > 1 ? `${dm(s)}–${dm(e)}` : dm(s);
}

export const shortDate = (iso: string) => {
  const d = parse(iso);
  return Number.isNaN(d.getTime()) ? iso : `${dm(d)}.${String(d.getFullYear()).slice(2)}`;
};

export const money = (n: number) => `₴${new Intl.NumberFormat("uk-UA").format(n).replace(/ /g, " ")}`;

export const initials = (name: string) =>
  name.split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase() || "?";

/* ───────── Icons ───────── */

type IconProps = { size?: number; className?: string };
const base = (size: number) =>
  ({ width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true }) as const;

export const ArrowRight = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><path d="M5 12h14M13 6l6 6-6 6" /></svg>;
export const ArrowLeft = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><path d="M19 12H5M11 6l-6 6 6 6" /></svg>;
export const ChevronDown = ({ size = 18, className }: IconProps) => <svg {...base(size)} className={className}><path d="m6 9 6 6 6-6" /></svg>;
export const ChevronRight = ({ size = 18, className }: IconProps) => <svg {...base(size)} className={className}><path d="m9 6 6 6-6 6" /></svg>;
export const ClockIcon = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>;
export const UsersIcon = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><circle cx="9" cy="8" r="3.2" /><path d="M3.5 19c.6-3 2.8-4.6 5.5-4.6s4.9 1.6 5.5 4.6" /><path d="M16 5.2a3 3 0 0 1 0 5.6M17.5 14.6c1.6.5 2.7 1.9 3 4.4" /></svg>;
export const MountainIcon = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><path d="m3 19 6.5-11 4 6.5 2-3L21 19z" /><path d="m8 10.5 1.5 1.5 1.5-1.5" /></svg>;
export const PlusIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} strokeWidth={1.4} className={className}><path d="M12 4v16M4 12h16" /></svg>;
export const CloseIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} strokeWidth={1.4} className={className}><path d="M5 5l14 14M19 5 5 19" /></svg>;
export const SlidersIcon = ({ size = 16, className }: IconProps) => <svg {...base(size)} className={className}><path d="M4 7h9M17 7h3M4 17h3M11 17h9" /><circle cx="15" cy="7" r="2" /><circle cx="9" cy="17" r="2" /></svg>;
export const QuizIcon = ({ size = 26, className }: IconProps) => <svg {...base(size)} className={className}><path d="M5 5h14M5 9.5h14M5 14h7M5 18.5h5" /><path d="m14.5 17 2 2 3.5-4" /></svg>;
export const CalendarCheckIcon = ({ size = 26, className }: IconProps) => <svg {...base(size)} className={className}><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /><path d="m9 15 2 2 4-4" /></svg>;
export const PeaksIcon = ({ size = 26, className }: IconProps) => <svg {...base(size)} className={className}><path d="m2.5 19 7-11 4.5 7 2-3 5.5 7z" /></svg>;
export const HikerIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} className={className}><circle cx="12.5" cy="4.5" r="1.8" /><path d="M11 21l1.5-6-2.5-2.5 1-5 3 2.5h3M9.5 12.5 7 21M16.5 8v13" /><path d="M10.5 7.5 8 8.5 7 12" /></svg>;
export const TentIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} className={className}><path d="M12 4 3 20h18z" /><path d="M12 4v16M9 20l3-6 3 6" /></svg>;
export const LiftIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} className={className}><path d="M3 5l18-2M12 4v5" /><rect x="6" y="9" width="12" height="10" rx="2" /><path d="M6 13h12M10 9v4M14 9v4" /></svg>;
export const LakeIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} className={className}><path d="m3 13 5-8 3 5 2-2 4 5" /><path d="M3 17c2 1.2 3.5 1.2 5 0s3-1.2 4.5 0 3 1.2 4.5 0 3-1.2 4 0" /></svg>;
export const GridIcon = ({ size = 22, className }: IconProps) => <svg {...base(size)} className={className}><rect x="4" y="4" width="6.5" height="6.5" rx="1.5" /><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5" /><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5" /><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5" /></svg>;

export function StarIcon({ filled = true, size = 22 }: { filled?: boolean; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className={filled ? "text-star" : "text-zinc-300"}>
      <path fill="currentColor" d="m12 2.5 2.9 6 6.6.8-4.9 4.6 1.3 6.6L12 17.2l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z" />
    </svg>
  );
}

export function Stars({ value, size = 22 }: { value: number; size?: number }) {
  return (
    <div className="flex gap-1" aria-label={`Оцінка ${value} з 5`}>
      {Array.from({ length: 5 }).map((_, i) => <StarIcon key={i} filled={i < value} size={size} />)}
    </div>
  );
}

/* ───────── Torn-paper edge ───────── */

function jaggedPath(seed: number) {
  let s = seed;
  const rnd = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
  const n = 110;
  let d = "M0 40 L0 24";
  for (let i = 1; i <= n; i++) {
    const x = ((i / n) * 1440).toFixed(1);
    const spike = rnd() > 0.82 ? rnd() * 12 : 0;
    const y = (12 + rnd() * 16 - spike).toFixed(1);
    d += ` L${x} ${y}`;
  }
  return d + " L1440 40 Z";
}
const EDGES = [jaggedPath(7), jaggedPath(42), jaggedPath(1337)];

/** White torn-paper edge laid over the top or bottom of a photo section. */
export function TornEdge({ side, variant = 0 }: { side: "top" | "bottom"; variant?: 0 | 1 | 2 }) {
  return (
    <svg
      viewBox="0 0 1440 40"
      preserveAspectRatio="none"
      aria-hidden="true"
      className={
        "pointer-events-none absolute left-0 z-10 h-6 w-full text-white drop-shadow-[0_-2px_3px_rgba(0,0,0,0.12)] sm:h-10 " +
        (side === "bottom" ? "-bottom-px" : "-top-px rotate-180")
      }
    >
      <path d={EDGES[variant]} fill="currentColor" />
    </svg>
  );
}

/* ───────── Section heading ───────── */

export function SectionHead({ title, text, className = "" }: { title: React.ReactNode; text?: React.ReactNode; className?: string }) {
  return (
    <div className={"mx-auto max-w-2xl text-center " + className}>
      <h2 className="text-3xl font-bold tracking-tight text-ink sm:text-[44px] sm:leading-tight">{title}</h2>
      {text && <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-ink/80">{text}</p>}
    </div>
  );
}

export function MoreLink({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <Link to={to} className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-sm font-semibold text-ink transition hover:text-navy">
      {children} <ArrowRight />
    </Link>
  );
}

/* ───────── Tour card ───────── */

export interface CardData {
  departure_id: number;
  tour_id: number;
  tour_title: string;
  region: string;
  difficulty: string;
  duration_days: number;
  start_date: string;
  price_uah: number;
  seats_left: number;
  cover_photo: string | null;
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex min-w-0 items-center gap-1.5">
      <span className="shrink-0 text-ink">{icon}</span>
      <span className="min-w-0 leading-tight">
        <span className="block truncate text-[10px] text-zinc-500">{label}</span>
        <span className="block truncate text-xs font-bold text-navy">{value}</span>
      </span>
    </div>
  );
}

export function TourCard({ c, recommended = false }: { c: CardData; recommended?: boolean }) {
  const soldOut = c.seats_left <= 0;
  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl bg-white shadow-card transition hover:-translate-y-1 hover:shadow-[0_10px_28px_rgba(9,43,78,0.2)]">
      <Link to={`/tours/${c.tour_id}`} className="relative block h-56 overflow-hidden sm:h-[250px]" aria-label={c.tour_title}>
        <img src={photoFor(c.tour_id, c.cover_photo)} alt="" loading="lazy" className="h-full w-full object-cover transition duration-500 group-hover:scale-105" />
        {recommended && (
          <span className="absolute left-3 top-3 rounded-full bg-olive px-4 py-1 text-[11px] font-semibold text-white">Рекомендуємо</span>
        )}
        <span className="absolute right-3 top-3 max-w-[55%] truncate rounded-full bg-olive px-4 py-1 text-[11px] font-semibold text-white">{c.region}</span>
        <span className="absolute bottom-3 left-3 rounded-lg bg-navy px-3 py-1 text-base font-medium text-white">
          {dateRange(c.start_date, c.duration_days)}
        </span>
      </Link>
      <div className="flex flex-1 flex-col p-5 pt-3">
        <h3 className="line-clamp-1 text-xl text-ink">{c.tour_title}</h3>
        <div className="mt-2 grid grid-cols-3 gap-2">
          <Stat icon={<ClockIcon />} label="Тривалість" value={daysLabel(c.duration_days)} />
          <Stat icon={<UsersIcon />} label="Вільні місця" value={soldOut ? "немає" : seatsLabel(c.seats_left)} />
          <Stat icon={<MountainIcon />} label="Складність" value={LEVEL[c.difficulty] ?? c.difficulty} />
        </div>
        <div className="mt-auto flex items-center justify-between gap-3 pt-4">
          <p className="whitespace-nowrap text-xl text-ink">
            {money(c.price_uah)} <span className="text-sm text-zinc-600">/особа</span>
          </p>
          <Link to={`/tours/${c.tour_id}`} className={btnPrimary("sm") + " px-5"}>
            {soldOut ? "Детальніше" : "Забронювати"}
          </Link>
        </div>
      </div>
    </article>
  );
}

export const CardGrid = ({ children }: { children: React.ReactNode }) => (
  <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 lg:gap-[26px]">{children}</div>
);

export function CardSkeletons({ n = 3 }: { n?: number }) {
  return (
    <CardGrid>
      {Array.from({ length: n }).map((_, i) => (
        <div key={i} className="animate-pulse overflow-hidden rounded-2xl bg-white shadow-card" aria-hidden="true">
          <div className="h-[250px] bg-mist" />
          <div className="space-y-3 p-5">
            <div className="h-5 w-1/2 rounded-full bg-mist" />
            <div className="h-3 w-full rounded-full bg-mist" />
            <div className="flex justify-between pt-2"><div className="h-6 w-24 rounded-full bg-mist" /><div className="h-8 w-28 rounded-full bg-mist" /></div>
          </div>
        </div>
      ))}
    </CardGrid>
  );
}

/* ───────── Review card ───────── */

export function Avatar({ name, src, size = "h-10 w-10 text-sm" }: { name: string; src?: string | null; size?: string }) {
  return src ? (
    <img src={src} alt="" className={size + " shrink-0 rounded-full object-cover"} />
  ) : (
    <span className={size + " flex shrink-0 items-center justify-center rounded-full bg-navy-50 font-bold text-navy"}>{initials(name)}</span>
  );
}

export function ReviewCard({ name, date, rating, text, footer }: { name: string; date: string; rating: number; text: string; footer?: React.ReactNode }) {
  return (
    <figure className="flex h-full flex-col rounded-2xl border border-zinc-500/70 bg-white p-6 sm:px-8 sm:py-7">
      <figcaption className="flex items-center gap-3">
        <Avatar name={name} />
        <span className="min-w-0">
          <span className="block truncate text-sm font-bold text-ink">{name}</span>
          <span className="block text-xs text-zinc-600">{date}</span>
        </span>
      </figcaption>
      <div className="mt-4"><Stars value={rating} /></div>
      <blockquote className="mt-4 whitespace-pre-line text-sm leading-relaxed text-ink">“{text}”</blockquote>
      {footer && <div className="mt-auto pt-5">{footer}</div>}
    </figure>
  );
}

/* ───────── Blurred-photo CTA banner ───────── */

export function QuizCta({ tone = "navy" }: { tone?: "navy" | "olive" }) {
  return (
    <section className="relative isolate overflow-hidden py-24 sm:py-32">
      <img src={IMG.blur} alt="" aria-hidden="true" className="absolute inset-0 -z-20 h-full w-full scale-110 object-cover blur-[2px]" />
      <div className="absolute inset-0 -z-10 bg-black/15" />
      <TornEdge side="top" variant={1} />
      <TornEdge side="bottom" variant={2} />
      <div className={container + " text-center text-white"}>
        <h2 className="mx-auto max-w-4xl text-3xl font-bold tracking-tight drop-shadow sm:text-5xl">Не знаєте, який маршрут обрати?</h2>
        <p className="mx-auto mt-5 max-w-2xl text-sm leading-relaxed text-white/95 drop-shadow sm:text-base">
          Дайте відповідь на кілька простих запитань — і ми підберемо ідеальний похід під ваш досвід, темп та вподобання!
        </p>
        <Link to="/quiz" className={(tone === "olive" ? btnOlive() : btnPrimary()) + " mt-8"}>
          Пройти квіз <ArrowRight />
        </Link>
      </div>
    </section>
  );
}

/* ───────── Notices ───────── */

export function Notice({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-zinc-300 bg-mist p-8 text-center">
      <p className="text-sm text-ink/80">{children}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

