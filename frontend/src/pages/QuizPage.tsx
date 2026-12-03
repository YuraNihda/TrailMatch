import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { request } from "../api/client";
import { messageFor } from "../api/errors";
import type { QuizQuestion, Recommendations } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { alertCls, btnGhost, btnPrimary, fieldCls, labelCls } from "../shared/styles";
import { ArrowLeft, ArrowRight } from "../shared/tm";

// ASSUMPTION A-1 (see backend docs/OPEN_QUESTIONS Q-2): the backend rule "beginner => easy only" needs an
// explicit experience level, and the budget filter needs a number. These two steps are NOT from the wireframes;
// the remaining steps come from the backend quiz_questions table (content pending, Q-3).
const EXPERIENCE: { value: string; label: string }[] = [
  { value: "beginner", label: "Новачок — майже не ходив(-ла) в гори" },
  { value: "intermediate", label: "Маю досвід одноденних і коротких походів" },
  { value: "advanced", label: "Досвідчений(-а) — комфортно на складних маршрутах" },
];

/* ───────── Layout shell (shared by loading / error / quiz) ───────── */

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <section className="bg-white px-4 py-8 sm:py-10">
      <div className="mx-auto w-full max-w-[1080px] rounded-3xl bg-mist px-5 py-8 shadow-card sm:px-12 sm:py-10">{children}</div>
    </section>
  );
}

/* ───────── Page ───────── */

export function QuizPage() {
  const { user } = useAuth();
  const nav = useNavigate();
  const questions = useQuery({ queryKey: ["quiz-questions"], queryFn: () => request<QuizQuestion[]>("/quiz/questions") });
  const [step, setStep] = useState(0);
  const [values, setValues] = useState<Record<string, string>>({});

  const submit = useMutation({
    mutationFn: () => {
      const answers: Record<string, string> = {};
      for (const [k, v] of Object.entries(values)) if (v && k !== "experience" && k !== "budget") answers[k] = v;
      return request<Recommendations>("/quiz/submissions", {
        method: "POST",
        body: { experience_level: values.experience, budget_max_uah: values.budget ? Number(values.budget) : undefined, answers },
      });
    },
    onSuccess: (result) => nav("/recommended", { state: { result } }),
  });

  if (questions.isPending) {
    return (
      <Shell>
        <div className="flex items-center justify-center gap-3 py-16 text-sm text-zinc-600" role="status" aria-live="polite">
          <span className="h-5 w-5 animate-spin rounded-full border-2 border-track border-t-navy" aria-hidden="true" />
          Завантаження квізу…
        </div>
      </Shell>
    );
  }

  if (questions.isError) {
    return (
      <Shell>
        <div className="py-10 text-center">
          <p role="alert" className="text-sm text-ink/80">{messageFor(questions.error)}</p>
          <button type="button" onClick={() => questions.refetch()} className={btnPrimary("md") + " mt-5"}>Спробувати ще раз</button>
        </div>
      </Shell>
    );
  }

  // The quiz is data-driven. If the backend has no dedicated "experience"/"budget" questions yet,
  // built-in ones are prepended (the API needs both fields).
  const fromServer = [...questions.data].sort((x, y) => x.position - y.position);
  const has = (k: string) => fromServer.some((x) => x.key === k);
  const builtin: QuizQuestion[] = [];
  if (!has("experience")) builtin.push({ id: -1, position: 0, key: "experience", kind: "choice", text: "Який у вас досвід походів?", options: EXPERIENCE });
  if (!has("budget")) builtin.push({ id: -2, position: 0, key: "budget", kind: "number", text: "Який ваш бюджет на одну людину, ₴?", options: [] });
  const steps = [...builtin, ...fromServer];
  const total = steps.length;
  const last = step === total - 1;
  const q = steps[step];
  const qKey = q.key ?? String(q.id);
  const canNext = q.key !== "experience" || !!values[qKey]; // only experience is mandatory

  return (
    <Shell>
      {/* Progress */}
      <div className="mx-auto max-w-[930px]">
        <p className="text-center text-sm font-bold uppercase tracking-[0.2em] text-zinc-600">Запитання {step + 1} з {total}</p>
        <div
          className="mt-3 h-3 overflow-hidden rounded-full bg-track"
          role="progressbar"
          aria-valuemin={1}
          aria-valuemax={total}
          aria-valuenow={step + 1}
          aria-label="Прогрес квізу"
        >
          <div className="h-full rounded-full bg-navy transition-all duration-300" style={{ width: `${((step + 1) / total) * 100}%` }} />
        </div>
      </div>

      {/* Step */}
      <div className="mt-10">
        <QuestionInput q={q} value={values[qKey] ?? ""} onChange={(v) => setValues({ ...values, [qKey]: v })} />
        {q.key !== "experience" && <p className="mt-4 text-center text-xs text-zinc-500">Можна пропустити</p>}
      </div>

      {submit.isError && <p role="alert" className={alertCls + " mt-6 text-center"}>{messageFor(submit.error)}</p>}

      {/* Navigation */}
      <div className="mt-8 flex items-center justify-between gap-3">
        <button type="button" className={btnGhost("md") + " bg-transparent"} disabled={step === 0} onClick={() => setStep(step - 1)}>
          <ArrowLeft /> Назад
        </button>
        {last ? (
          <button type="button" className={btnPrimary("md")} disabled={!canNext || submit.isPending} onClick={() => submit.mutate()}>
            {submit.isPending ? "Підбираємо…" : <>Показати тури <ArrowRight /></>}
          </button>
        ) : (
          <button type="button" className={btnPrimary("md")} disabled={!canNext} onClick={() => setStep(step + 1)}>
            Далі <ArrowRight />
          </button>
        )}
      </div>

      {user && !user.personalization_consent && (
        <p className="mt-6 text-center text-xs text-zinc-600">
          Результати не збережуться, бо немає згоди на персоналізацію.{" "}
          <Link to="/profile" className="font-semibold text-navy underline underline-offset-2">Увімкнути в профілі</Link>
        </p>
      )}
    </Shell>
  );
}

/* ───────── Question input by kind ───────── */

const titleCls = "mb-6 w-full text-center text-2xl font-bold tracking-tight text-ink sm:text-[36px] sm:leading-tight";
const optionCls = (selected: boolean) =>
  "flex w-full cursor-pointer items-center justify-center rounded-full border px-6 py-3 text-center text-sm font-semibold transition sm:text-lg " +
  "focus-within:ring-2 focus-within:ring-navy/40 " +
  (selected ? "border-navy bg-navy text-white" : "border-navy/70 bg-white text-ink hover:bg-navy-50");

function QuestionInput({ q, value, onChange }: { q: QuizQuestion; value: string; onChange: (v: string) => void }) {
  if (q.kind === "choice") {
    return (
      <fieldset className="space-y-3.5">
        <legend className={titleCls}>{q.text}</legend>
        {q.options.map((o) => (
          <label key={o.value} className={optionCls(value === o.value)}>
            <input type="radio" name="choice" className="sr-only" checked={value === o.value} onChange={() => onChange(o.value)} />
            {o.label}
          </label>
        ))}
      </fieldset>
    );
  }
  if (q.kind === "multi_choice") {
    const picked = value ? value.split(",") : [];
    const toggle = (v: string) => onChange((picked.includes(v) ? picked.filter((x) => x !== v) : [...picked, v]).join(","));
    return (
      <fieldset className="space-y-3.5">
        <legend className={titleCls}>{q.text}</legend>
        <p className="-mt-3 mb-2 text-center text-xs text-zinc-500">Можна обрати кілька варіантів</p>
        {q.options.map((o) => (
          <label key={o.value} className={optionCls(picked.includes(o.value))}>
            <input type="checkbox" className="sr-only" checked={picked.includes(o.value)} onChange={() => toggle(o.value)} />
            {o.label}
          </label>
        ))}
      </fieldset>
    );
  }
  if (q.kind === "date_range") {
    const [from = "", to = ""] = value.split("/");
    const set = (f: string, t: string) => onChange(f ? `${f}/${t || f}` : "");
    return (
      <div>
        <h1 className={titleCls}>{q.text}</h1>
        <div className="mx-auto grid max-w-md grid-cols-2 gap-3">
          <label className={labelCls}>Від<input className={fieldCls} type="date" value={from} onChange={(e) => set(e.target.value, to)} /></label>
          <label className={labelCls}>До<input className={fieldCls} type="date" value={to} min={from} onChange={(e) => set(from, e.target.value)} /></label>
        </div>
      </div>
    );
  }
  return (
    <div>
      <h1 className={titleCls}>{q.text}</h1>
      <input
        className="mx-auto block w-full max-w-sm rounded-full border border-navy/70 bg-white px-6 py-3 text-center text-lg text-ink focus:outline-none focus:ring-2 focus:ring-navy/30 [appearance:textfield]"
        type={q.kind === "number" ? "number" : "text"}
        inputMode={q.kind === "number" ? "numeric" : undefined}
        min={q.kind === "number" ? 1 : undefined}
        maxLength={q.kind === "text" ? 100 : undefined}
        aria-label={q.text}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
