import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { request } from "../api/client";
import { messageFor } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { alertCls, btnWhite, btnWhiteOutline } from "../shared/styles";
import { ArrowRight, ReviewCard } from "../shared/tm";
import {
  Badge,
  BookingRow,
  EXPERIENCE,
  MiniCard,
  Notice,
  REVIEW_STATUS,
  SECTIONS,
  SectionTitle,
  Star,
  USER_ME,
  btnGhost,
  btnPrimary,
  btnSave,
  container,
  fieldCls,
  fmtDate,
  glass,
  initials,
} from "./profileParts";
import type { BookingApi, QuestionApi, RecommendationsApi, ReviewApi, SubmissionApi, UserApi } from "./profileParts";

const label = "text-xs font-bold text-ink";

export function ProfilePage() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();

  const [active, setActive] = useState("details");
  const [editing, setEditing] = useState(false);
  const [profile, setProfile] = useState<UserApi | null>((user as UserApi | null) ?? null);
  const [reviewFor, setReviewFor] = useState<BookingApi | null>(null);
  const [rating, setRating] = useState(5);
  const [reviewText, setReviewText] = useState("");

  const bookings = useQuery({ queryKey: ["bookings-me"], queryFn: () => request<BookingApi[]>("/bookings/me"), enabled: !!user });
  const reviews = useQuery({ queryKey: ["reviews-me"], queryFn: () => request<ReviewApi[]>("/reviews/me"), enabled: !!user });
  const submissions = useQuery({ queryKey: ["submissions-me"], queryFn: () => request<SubmissionApi[]>("/quiz/submissions/me"), enabled: !!user });
  const questions = useQuery({ queryKey: ["quiz-questions"], queryFn: () => request<QuestionApi[]>("/quiz/questions"), enabled: !!user });

  const lastSubmission = submissions.data?.[0];
  const recs = useQuery({
    queryKey: ["recommendations-me"],
    queryFn: () => request<RecommendationsApi>("/recommendations"),
    enabled: !!user && !!lastSubmission && !!profile?.personalization_consent,
    retry: false,
  });

  const saveProfile = useMutation({
    mutationFn: (body: { full_name: string; phone: string | null; personalization_consent: boolean }) =>
      request<UserApi>(USER_ME, { method: "PATCH", body }),
    onSuccess: (u) => {
      setProfile(u);
      setEditing(false);
      qc.invalidateQueries({ queryKey: ["recommendations-me"] });
    },
  });

  const pay = useMutation({
    mutationFn: (id: string) => request(`/bookings/${id}/payments`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bookings-me"] }),
  });

  const sendReview = useMutation({
    mutationFn: () => request("/reviews", { method: "POST", body: { booking_id: reviewFor!.id, rating, text: reviewText.trim() } }),
    onSuccess: () => {
      setReviewFor(null);
      setReviewText("");
      setRating(5);
      qc.invalidateQueries({ queryKey: ["reviews-me"] });
    },
  });

  if (!user || !profile) return <Navigate to="/login" replace state={{ from: "/profile" }} />;

  const today = new Date().toISOString().slice(0, 10);
  const all = bookings.data ?? [];
  const future = all.filter((b) => b.start_date >= today);
  const past = all.filter((b) => b.start_date < today);
  const reviewedTours = new Set((reviews.data ?? []).map((r) => r.tour_id));

  function go(id: string) {
    setActive(id);
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function startReview(b: BookingApi) {
    setReviewFor(b);
    go("reviews");
  }

  function submitProfile(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const full_name = `${String(fd.get("first_name") ?? "").trim()} ${String(fd.get("last_name") ?? "").trim()}`.trim();
    const phone = String(fd.get("phone") ?? "").trim();
    saveProfile.mutate({ full_name, phone: phone || null, personalization_consent: fd.get("consent") === "on" });
  }

  function answerRows(): { q: string; a: string }[] {
    if (!lastSubmission) return [];
    const rows = [
      { q: "Досвід", a: EXPERIENCE[lastSubmission.experience_level] ?? lastSubmission.experience_level },
      { q: "Бюджет", a: lastSubmission.budget_max_uah ? `до ₴${lastSubmission.budget_max_uah.toLocaleString("uk-UA")}` : "Без обмежень" },
    ];
    for (const [qid, val] of Object.entries(lastSubmission.answers)) {
      const question = questions.data?.find((x) => x.key === qid || String(x.id) === qid);
      if (!question || qid === "experience" || qid === "budget") continue; // experience and budget are shown above
      const label = (v: string) => question.options.find((o) => o.value === v)?.label ?? v;
      const text = question.kind === "date_range"
        ? val.split("/").map((d) => new Date(d).toLocaleDateString("uk-UA", { day: "numeric", month: "long", year: "numeric" })).join(" - ")
        : val.split(",").map((v) => label(v.trim())).join(", ");
      rows.push({ q: question.text, a: text });
    }
    return rows;
  }

  const [firstName, ...rest] = profile.full_name.split(" ");
  const lastName = rest.join(" ");

  const renderBooking = (b: BookingApi, isPast: boolean) => (
    <BookingRow
      key={b.id}
      b={b}
      isPast={isPast}
      alreadyReviewed={reviewedTours.has(b.tour_id)}
      paying={pay.isPending && pay.variables === b.id}
      onPay={(id) => pay.mutate(id)}
      onReview={startReview}
    />
  );

  return (
    <div className="overflow-x-clip bg-white pb-16">
      {/* Банер профілю */}
      <section className="bg-navy text-white">
        <div className={container + " flex flex-col gap-6 py-7 sm:flex-row sm:items-center sm:justify-between sm:px-10 lg:px-[60px]"}>
          <div className="flex items-center gap-5 sm:gap-7">
            <span className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full border-4 border-white/10 bg-olive-100 text-2xl font-bold text-navy sm:h-[124px] sm:w-[124px] sm:text-4xl">
              {initials(profile.full_name)}
            </span>
            <div className="min-w-0">
              <h1 className="truncate text-3xl font-bold tracking-tight sm:text-[44px] sm:leading-tight">{profile.full_name}</h1>
              <p className="mt-0.5 truncate text-sm font-semibold text-white/50 sm:text-base">
                {profile.email}{profile.phone ? ` · ${profile.phone}` : ""}
              </p>
            </div>
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={() => { setEditing(true); go("details"); }} className={btnWhite("md")}>Редагувати</button>
            <button type="button" onClick={() => { logout(); nav("/"); }} className={btnWhiteOutline("md")}>Вийти</button>
          </div>
        </div>
      </section>

      <div className="mx-auto grid w-full max-w-[1440px] gap-8 px-4 pt-12 sm:px-6 lg:grid-cols-[250px_1fr] lg:gap-11 lg:px-[54px]">
        {/* Бічне меню */}
        <aside className="lg:sticky lg:top-28 lg:self-start">
          <nav aria-label="Розділи профілю" className="no-scrollbar flex gap-2 overflow-x-auto lg:flex-col lg:gap-0 lg:overflow-visible lg:rounded-2xl lg:border lg:border-zinc-400">
            {SECTIONS.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => go(s.id)}
                aria-current={active === s.id ? "true" : undefined}
                className={
                  "shrink-0 rounded-2xl px-4 py-4 text-left text-sm font-bold transition lg:px-4 lg:py-[18px] " +
                  "focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40 " +
                  (active === s.id ? "bg-olive text-white" : "text-ink hover:bg-mist")
                }
              >
                {s.label}
              </button>
            ))}
          </nav>
        </aside>

        <div className="min-w-0 space-y-12">
          {/* Мої дані */}
          <section>
            <SectionTitle id="details">Мої дані</SectionTitle>
            <form key={String(editing) + profile.full_name} onSubmit={submitProfile} className={glass + " p-5 sm:px-6 sm:py-5"}>
              <div className="grid gap-x-3 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                <label className={label}>
                  Ім'я
                  <input name="first_name" required maxLength={60} defaultValue={firstName} disabled={!editing} className={fieldCls} autoComplete="given-name" />
                </label>
                <label className={label}>
                  Прізвище
                  <input name="last_name" maxLength={60} defaultValue={lastName} disabled={!editing} className={fieldCls} autoComplete="family-name" />
                </label>
                <label className={label}>
                  Електронна пошта
                  <input value={profile.email} disabled readOnly className={fieldCls} />
                </label>
                <label className={label}>
                  Номер телефону
                  <input name="phone" type="tel" inputMode="tel" pattern="\+?[0-9]{9,15}" defaultValue={profile.phone ?? ""} disabled={!editing} placeholder="+380 XX XXX XX XX" className={fieldCls} autoComplete="tel" />
                </label>
              </div>

              <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-xs text-ink/80">
                <input type="checkbox" name="consent" defaultChecked={profile.personalization_consent} disabled={!editing} className="mt-0.5 h-4 w-4 rounded border-zinc-400 accent-olive" />
                Згоден(-на) на персоналізацію: зберігати результати квізу та показувати рекомендації.
              </label>

              {saveProfile.isError && <p role="alert" className={alertCls + " mt-4"}>{messageFor(saveProfile.error)}</p>}

              <div className="mt-4 flex gap-2">
                {editing ? (
                  <>
                    <button type="submit" disabled={saveProfile.isPending} className={btnSave}>{saveProfile.isPending ? "Збереження…" : "Зберегти"}</button>
                    <button type="button" onClick={() => setEditing(false)} className={btnGhost}>Скасувати</button>
                  </>
                ) : (
                  <button type="button" onClick={() => setEditing(true)} className={btnSave}>Редагувати</button>
                )}
              </div>
            </form>
          </section>

          {/* Мій квіз */}
          <section>
            <SectionTitle id="quiz">Мій квіз</SectionTitle>
            <div className={glass + " p-4 sm:p-5"}>
              {submissions.isPending && <p className="text-sm text-zinc-500">Завантаження…</p>}
              {submissions.isError && <p className="text-sm text-red-700">Не вдалося завантажити результати квізу.</p>}

              {submissions.isSuccess && !lastSubmission && (
                <Notice action={<Link to="/quiz" className={btnPrimary}>Пройти квіз <ArrowRight /></Link>}>
                  {profile.personalization_consent
                    ? "Ви ще не проходили квіз."
                    : "Результати квізу зберігаються лише за згоди на персоналізацію. Увімкніть її вище й пройдіть квіз."}
                </Notice>
              )}

              {lastSubmission && (
                <>
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                    <Badge tone="dark">Остання відповідь: {fmtDate(lastSubmission.created_at)}</Badge>
                    <Link to="/quiz" className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink hover:text-navy">Пройти знову <ArrowRight /></Link>
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
                    {answerRows().map((r, i) => (
                      <div key={i} className="rounded-xl bg-zinc-200/80 px-3.5 py-3">
                        <p className="line-clamp-2 text-[11px] text-zinc-600">{r.q}</p>
                        <p className="mt-1 text-sm font-semibold text-ink">{r.a}</p>
                      </div>
                    ))}
                  </div>

                  <div className="mt-6 flex items-end justify-between gap-4">
                    <h3 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">Рекомендовані тури</h3>
                    <Link to="/recommended" className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink hover:text-navy">Дивитись усі <ArrowRight /></Link>
                  </div>
                  <div className="mt-4">
                    {recs.isPending && recs.fetchStatus !== "idle" && <p className="text-sm text-zinc-500">Підбираємо тури…</p>}
                    {recs.isError && <p className="text-sm text-zinc-500">Рекомендації тимчасово недоступні.</p>}
                    {recs.isSuccess && recs.data.items.length === 0 && <p className="text-sm text-zinc-500">Поки що немає відповідних турів.</p>}
                    {recs.isSuccess && recs.data.items.length > 0 && (
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                        {recs.data.items.slice(0, 3).map((i) => <MiniCard key={i.card.departure_id} c={i.card} />)}
                      </div>
                    )}
                    {!profile.personalization_consent && <p className="text-sm text-zinc-500">Увімкніть згоду на персоналізацію, щоб бачити рекомендації.</p>}
                  </div>
                </>
              )}
            </div>
          </section>

          {/* Бронювання */}
          <section>
            <SectionTitle id="bookings">Мої бронювання</SectionTitle>
            {bookings.isPending && <p className="text-sm text-zinc-500">Завантаження…</p>}
            {bookings.isError && (
              <Notice action={<button type="button" onClick={() => bookings.refetch()} className={btnPrimary}>Спробувати ще раз</button>}>
                Не вдалося завантажити бронювання.
              </Notice>
            )}
            {pay.isError && <p role="alert" className={alertCls + " mb-4"}>{messageFor(pay.error)}</p>}

            {bookings.isSuccess && all.length === 0 && (
              <Notice action={<Link to="/tours" className={btnPrimary}>Переглянути тури</Link>}>У вас ще немає бронювань.</Notice>
            )}

            {future.length > 0 && (
              <>
                <h3 className="mb-3 text-xl font-bold text-ink">Майбутні поїздки</h3>
                <div className="space-y-3">{future.map((b) => renderBooking(b, false))}</div>
              </>
            )}
            {past.length > 0 && (
              <>
                <h3 className="mb-3 mt-6 text-xl font-bold text-ink">Минулі поїздки</h3>
                <div className="space-y-3">{past.map((b) => renderBooking(b, true))}</div>
              </>
            )}
          </section>

          {/* Відгуки */}
          <section>
            <SectionTitle id="reviews">Мої відгуки</SectionTitle>

            {reviewFor && (
              <form onSubmit={(e) => { e.preventDefault(); sendReview.mutate(); }} className={glass + " mb-8 p-5 sm:p-6"}>
                <h3 className="text-sm font-bold text-ink">{reviewFor.tour_title}</h3>
                <p className="mt-0.5 text-xs text-zinc-500">{fmtDate(reviewFor.start_date)}</p>

                <p className="mt-4 text-xs text-zinc-600">Ваша оцінка</p>
                <div className="mt-1.5 flex gap-1" role="radiogroup" aria-label="Оцінка">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      type="button"
                      role="radio"
                      aria-checked={rating === n}
                      aria-label={`${n} з 5`}
                      onClick={() => setRating(n)}
                      className="rounded-md p-0.5 transition hover:scale-110 focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40"
                    >
                      <Star filled={n <= rating} />
                    </button>
                  ))}
                </div>

                <label className="mt-4 block text-xs text-zinc-600">
                  Ваш відгук
                  <textarea
                    value={reviewText}
                    onChange={(e) => setReviewText(e.target.value)}
                    maxLength={3000}
                    rows={4}
                    placeholder="Розкажіть, як минув похід"
                    className="mt-1.5 w-full rounded-lg border border-zinc-500 px-3 py-2.5 text-sm text-ink placeholder-zinc-400 focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20"
                  />
                </label>

                {sendReview.isError && <p role="alert" className={alertCls + " mt-4"}>{messageFor(sendReview.error)}</p>}

                <div className="mt-4 flex gap-3">
                  <button type="submit" disabled={sendReview.isPending} className={btnPrimary}>{sendReview.isPending ? "Надсилання…" : "Надіслати"}</button>
                  <button type="button" onClick={() => setReviewFor(null)} className={btnGhost}>Скасувати</button>
                </div>
              </form>
            )}

            {reviews.isPending && <p className="text-sm text-zinc-500">Завантаження…</p>}
            {reviews.isSuccess && (reviews.data?.length ?? 0) === 0 && !reviewFor && (
              <Notice>Ви ще не залишали відгуків. Після завершеного походу натисніть «Залишити відгук» у минулих поїздках.</Notice>
            )}

            {(reviews.data?.length ?? 0) > 0 && (
              <>
                <h3 className="mb-3 text-xl font-bold text-ink">Опубліковані відгуки</h3>
                <div className="-mx-4 flex snap-x gap-4 overflow-x-auto px-4 pb-3 sm:mx-0 sm:px-0 [scrollbar-width:thin]">
                  {reviews.data!.map((r) => (
                    <div key={r.id} className="w-[85%] shrink-0 snap-start sm:w-[48%] lg:w-[390px]">
                      <ReviewCard
                        name={profile.full_name}
                        date={fmtDate(r.created_at, { day: "2-digit", month: "2-digit", year: "2-digit" })}
                        rating={r.rating}
                        text={r.text || "Без тексту"}
                        footer={
                          <Badge tone={r.status === "published" ? "good" : r.status === "rejected" ? "bad" : "warn"}>
                            {REVIEW_STATUS[r.status] ?? r.status}
                          </Badge>
                        }
                      />
                    </div>
                  ))}
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
