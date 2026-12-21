import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { btnGhost as ghost, btnOlive, btnPrimary as primary, inputCls } from "../shared/styles";
import { StarIcon, TourCard, photoFor } from "../shared/tm";

export { container } from "../shared/styles";
export { initials } from "../shared/tm";

/* ───────── Типи (з app/schemas.py) ───────── */

export interface UserApi {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  personalization_consent: boolean;
}
export interface BookingApi {
  id: string;
  departure_id: number;
  tour_id: number;
  tour_title: string;
  start_date: string;
  participants: number;
  status: string;
  hold_expires_at: string | null;
  total_uah: number;
}
export interface ReviewApi {
  id: number;
  tour_id: number;
  rating: number;
  text: string;
  status: string;
  created_at: string;
}
export interface SubmissionApi {
  id: number;
  experience_level: string;
  budget_max_uah: number | null;
  answers: Record<string, string>;
  created_at: string;
}
export interface QuestionApi {
  id: number;
  position: number;
  key?: string | null;
  kind?: string;
  text: string;
  options: { value: string; label: string }[];
}
export interface CardApi {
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
export interface RecommendationsApi {
  items: { card: CardApi; score: number; reasons: string[] }[];
}

/* ───────── Константи ───────── */

export const USER_ME = "/users/me";

export const EXPERIENCE: Record<string, string> = {
  beginner: "Новачок",
  intermediate: "Середній рівень",
  advanced: "Досвідчений",
};
export const BOOKING_STATUS: Record<string, string> = {
  confirmed: "Підтверджено",
  pending_payment: "Очікує оплати",
  pending: "Очікує оплати",
  held: "Очікує оплати",
  expired: "Прострочено",
  cancelled: "Скасовано",
};
export const REVIEW_STATUS: Record<string, string> = {
  published: "Опубліковано",
  pending: "На модерації",
  hidden: "Прихований",
  rejected: "Відхилено",
};

export const SECTIONS = [
  { id: "details", label: "Мої дані" },
  { id: "quiz", label: "Мій квіз" },
  { id: "bookings", label: "Мої бронювання" },
  { id: "reviews", label: "Мої відгуки" },
];

/* ───────── Стилі ───────── */

export const glass = "rounded-2xl border border-zinc-500/70 bg-white";
export const btnPrimary = primary("md");
export const btnSave = btnOlive("md");
export const btnGhost = ghost("md") + " border-ink text-ink hover:bg-mist";
export const fieldCls = "mt-1 " + inputCls + " py-2 text-xs";

/* ───────── Допоміжне ───────── */

export const fmtDate = (
  iso: string,
  opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "long", year: "numeric" },
) => new Date(iso).toLocaleDateString("uk-UA", opts);

/* ───────── Малі компоненти ───────── */

export const Star = ({ filled }: { filled: boolean }) => <StarIcon filled={filled} size={24} />;

export function Stars({ value }: { value: number }) {
  return (
    <div className="flex gap-1" aria-label={`${value} з 5`}>
      {Array.from({ length: 5 }).map((_, i) => <StarIcon key={i} filled={i < value} size={20} />)}
    </div>
  );
}

export function SectionTitle({ id, children }: { id: string; children: ReactNode }) {
  return (
    <h2 id={id} className="mb-4 scroll-mt-28 pl-3 text-2xl font-bold tracking-tight text-ink sm:text-[32px]">
      {children}
    </h2>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "good" | "warn" | "bad" | "dark" }) {
  const tones = {
    neutral: "bg-zinc-200 text-ink",
    dark: "bg-ink text-white",
    good: "bg-olive text-white",
    warn: "bg-amber-100 text-amber-900",
    bad: "bg-red-100 text-red-800",
  };
  return <span className={"inline-block rounded-full px-4 py-1 text-[11px] font-semibold " + tones[tone]}>{children}</span>;
}

export function Notice({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-2xl bg-mist p-6 text-center">
      <p className="text-sm text-ink/75">{children}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function MiniCard({ c }: { c: CardApi }) {
  return <TourCard c={c} recommended />;
}

/* ───────── Рядок бронювання ───────── */

interface BookingRowProps {
  b: BookingApi;
  isPast: boolean;
  alreadyReviewed: boolean;
  paying: boolean;
  onPay: (id: string) => void;
  onReview: (b: BookingApi) => void;
}

export function BookingRow({ b, isPast, alreadyReviewed, paying, onPay, onReview }: BookingRowProps) {
  const holdActive = !!b.hold_expires_at && new Date(b.hold_expires_at) > new Date();
  const needsPayment = !isPast && b.status !== "confirmed" && holdActive;
  const canReview = isPast && b.status === "confirmed" && !alreadyReviewed;
  const holdExpired = b.status === "pending_payment" && !holdActive;
  const tone = b.status === "confirmed" ? "good" : needsPayment ? "warn" : b.status === "expired" || b.status === "cancelled" || holdExpired ? "bad" : "neutral";

  return (
    <article className={glass + " flex flex-col gap-4 p-3 sm:flex-row sm:items-center sm:p-2.5"}>
      <Link to={`/tours/${b.tour_id}`} className="block h-32 w-full shrink-0 overflow-hidden rounded-xl bg-ink sm:h-[140px] sm:w-[190px]">
        <img src={photoFor(b.tour_id)} alt="" loading="lazy" className="h-full w-full object-cover" />
      </Link>
      <div className="min-w-0 flex-1 sm:py-1">
        <p className="text-[11px] font-semibold text-zinc-600">{fmtDate(b.start_date)}</p>
        <h3 className="mt-1 truncate text-lg font-bold text-ink">{b.tour_title}</h3>
        <p className="mt-1 text-[11px] text-zinc-600">Учасників: {b.participants}</p>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <Badge tone={tone}>{holdExpired ? "Час на оплату минув" : BOOKING_STATUS[b.status] ?? b.status}</Badge>
          {needsPayment && b.hold_expires_at && (
            <span className="text-[11px] text-zinc-600">
              Місце утримується до {new Date(b.hold_expires_at).toLocaleTimeString("uk-UA", { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
        </div>
      </div>
      <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end sm:self-stretch sm:py-1 sm:pr-2">
        <p className="text-right">
          <span className="block text-xl text-ink">₴{b.total_uah.toLocaleString("uk-UA")}</span>
          <span className="block text-[11px] text-zinc-500">загалом</span>
        </p>
        {needsPayment ? (
          <button type="button" disabled={paying} onClick={() => onPay(b.id)} className={btnPrimary + " min-w-[160px]"}>
            {paying ? "Оплата…" : "Оплатити"}
          </button>
        ) : canReview ? (
          <button type="button" onClick={() => onReview(b)} className={btnGhost + " min-w-[160px]"}>Залишити відгук</button>
        ) : (
          <Link to={`/tours/${b.tour_id}`} className={btnGhost + " min-w-[160px]"}>Детальніше</Link>
        )}
      </div>
    </article>
  );
}
