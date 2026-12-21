import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { request } from "../../api/client";
import { messageFor } from "../../api/errors";
import type { Booking, TourDetail } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { alertCls, btnPrimary } from "../../shared/styles";
import { ChevronDown, dateRange, money, peopleLabel } from "../../shared/tm";

export function BookingWidget({ tour }: { tour: TourDetail }) {
  const { user } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const qc = useQueryClient();
  const deps = tour.departures;
  const firstFree = deps.find((d) => d.seats_left > 0)?.id ?? deps[0]?.id ?? 0;
  const [depId, setDepId] = useState(firstFree);
  const [n, setN] = useState(1);
  useEffect(() => { setDepId(firstFree); }, [firstFree]);
  const dep = deps.find((d) => d.id === depId);

  const book = useMutation({
    mutationFn: () => request<Booking>("/bookings", { method: "POST", body: { departure_id: depId, participants: n } }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["bookings"] });
      void qc.invalidateQueries({ queryKey: ["bookings-me"] });
      void qc.invalidateQueries({ queryKey: ["tour", tour.id] });
      nav("/profile");
    },
  });

  if (!dep) {
    return <div className="rounded-2xl bg-white p-6 text-sm text-zinc-600 shadow-card">Найближчих виїздів поки немає.</div>;
  }
  const max = Math.min(20, Math.max(dep.seats_left, 1));
  const soldOut = dep.seats_left === 0;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!user) { nav("/login", { state: { from: loc.pathname } }); return; }
    book.mutate();
  }

  const stepBtn =
    "flex h-8 w-8 items-center justify-center rounded-full text-lg text-navy transition hover:bg-mist disabled:opacity-30";

  return (
    <form onSubmit={submit} className="space-y-4 rounded-2xl bg-white p-5 text-ink shadow-card">
      <label className="relative block">
        <span className="sr-only">Дата виїзду</span>
        <select
          className="w-full cursor-pointer appearance-none bg-transparent pr-8 text-base font-medium focus:outline-none"
          value={depId}
          onChange={(e) => { setDepId(Number(e.target.value)); setN(1); }}
        >
          {deps.map((d) => (
            <option key={d.id} value={d.id}>
              {dateRange(d.start_date, tour.duration_days)}{d.seats_left === 0 ? " — місць немає" : ""}
            </option>
          ))}
        </select>
        <ChevronDown size={16} className="pointer-events-none absolute right-0 top-1/2 -translate-y-1/2" />
      </label>

      <p className="-mt-1">
        <span className="text-2xl">{money(dep.price_uah)}</span> <span className="text-sm text-zinc-600">/особа</span>
      </p>
      {(dep.guide || dep.meeting_point) && (
        <ul className="space-y-1 text-xs text-zinc-600">
          {dep.guide && <li>Гід: {dep.guide.name}</li>}
          {dep.meeting_point && <li>Точка збору: {dep.meeting_point}</li>}
        </ul>
      )}

      <div className="flex items-center justify-between rounded-xl border border-zinc-500 px-2 py-1.5">
        <button type="button" className={stepBtn} aria-label="Менше учасників" disabled={soldOut || n <= 1} onClick={() => setN(n - 1)}>−</button>
        <output aria-live="polite" className="text-sm">{peopleLabel(n)}</output>
        <button type="button" className={stepBtn} aria-label="Більше учасників" disabled={soldOut || n >= max} onClick={() => setN(n + 1)}>+</button>
      </div>

      {n > 1 && (
        <div className="flex items-center justify-between text-sm">
          <span className="text-zinc-600">Разом</span>
          <b>{money(dep.price_uah * n)}</b>
        </div>
      )}

      {book.isError && <p role="alert" className={alertCls}>{messageFor(book.error)}</p>}

      <button type="submit" className={btnPrimary("md") + " w-full py-3 text-base"} disabled={soldOut || book.isPending}>
        {book.isPending ? "…" : soldOut ? "Місць немає" : user ? "Забронювати" : "Увійти й забронювати"}
      </button>
      <p className="text-center text-[10px] leading-snug text-zinc-500">Місце тимчасово бронюється на час оплати. Оплата — у вашому кабінеті.</p>
    </form>
  );
}
