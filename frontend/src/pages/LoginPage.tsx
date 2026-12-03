import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, messageFor } from "../api/errors";
import { useAuth } from "../auth/AuthContext";

/* Full-screen auth page (mockups "Login" / "Sign up"): form on the left, rounded photo on the right. */

type Mode = "login" | "register";
type Field = "first_name" | "last_name" | "email" | "phone" | "password" | "confirm_password" | "agree_terms";
type Errors = Partial<Record<Field, string>>;

const PHOTO: Record<Mode, string> = { login: "/img/auth-login.jpg", register: "/img/auth-signup.jpg" };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE_RE = /^\+?[0-9]{9,15}$/;
const cleanPhone = (p: string) => p.replace(/[\s()-]/g, "");

/** The generic API codes (unauthorized / conflict) read wrong on this form, so they are mapped here. */
function authError(e: unknown, mode: Mode): string {
  if (e instanceof ApiError) {
    if (mode === "login" && e.status === 401) return "Невірна електронна пошта або пароль.";
    if (mode === "register" && e.status === 409) return "Акаунт із такою поштою вже існує. Спробуйте увійти.";
    if (e.status === 422) return "Перевірте правильність заповнення полів.";
  }
  return messageFor(e);
}

function validate(mode: Mode, f: Record<Field, string | boolean>): Errors {
  const e: Errors = {};
  const email = String(f.email).trim();
  if (!email) e.email = "Вкажіть електронну пошту.";
  else if (!EMAIL_RE.test(email)) e.email = "Схоже, у пошті помилка.";
  if (!f.password) e.password = "Введіть пароль.";
  if (mode === "register") {
    if (!String(f.first_name).trim()) e.first_name = "Вкажіть ім'я.";
    const phone = cleanPhone(String(f.phone));
    if (phone && !PHONE_RE.test(phone)) e.phone = "Формат: +380XXXXXXXXX";
    if (String(f.password).length < 10) e.password = "Пароль має містити щонайменше 10 символів.";
    if (f.confirm_password !== f.password) e.confirm_password = "Паролі не збігаються.";
    if (!f.agree_terms) e.agree_terms = "Потрібна ваша згода.";
  }
  return e;
}

/* ───────── Pieces ───────── */

function Input({
  id, label, error, right, ...props
}: { id: string; label: string; error?: string; right?: React.ReactNode } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label htmlFor={id} className="sr-only">{label}</label>
      <div className="relative">
        <input
          id={id}
          placeholder={label}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-err` : undefined}
          className={
            "h-14 w-full rounded-[4px] border bg-white px-4 text-sm text-ink placeholder-zinc-400 transition " +
            "focus:outline-none focus:ring-2 disabled:bg-zinc-50 " +
            (error ? "border-red-400 focus:ring-red-200" : "border-zinc-500 focus:border-olive focus:ring-olive/20") +
            (right ? " pr-12" : "")
          }
          {...props}
        />
        {right && <div className="absolute inset-y-0 right-3 flex items-center">{right}</div>}
      </div>
      {error && <p id={`${id}-err`} className="mt-1.5 text-xs text-red-600">{error}</p>}
    </div>
  );
}

function EyeButton({ shown, onClick }: { shown: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={shown ? "Сховати пароль" : "Показати пароль"}
      className="flex h-8 w-8 items-center justify-center rounded text-zinc-400 transition hover:text-ink"
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
        <circle cx="12" cy="12" r="3" />
        {shown && <path d="M4 4l16 16" />}
      </svg>
    </button>
  );
}

function Checkbox({ checked, onChange, children, invalid }: { checked: boolean; onChange: (v: boolean) => void; children: React.ReactNode; invalid?: boolean }) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2.5 text-sm text-ink">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        aria-invalid={invalid}
        className={"h-5 w-5 shrink-0 cursor-pointer rounded-[4px] accent-olive " + (invalid ? "outline outline-2 outline-red-400" : "")}
      />
      <span>{children}</span>
    </label>
  );
}

/* ───────── Page ───────── */

export function LoginPage() {
  const { user, login, register } = useAuth();
  const nav = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/profile";
  const [params, setParams] = useSearchParams();
  const mode: Mode = params.get("mode") === "register" ? "register" : "login";
  const isLogin = mode === "login";

  const [f, setF] = useState<Record<Field, string | boolean>>({
    first_name: "", last_name: "", email: "", phone: "", password: "", confirm_password: "", agree_terms: false,
  });
  const [remember, setRemember] = useState(false);
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.title = (isLogin ? "Вхід" : "Реєстрація") + " — TrailMatch";
  }, [isLogin]);

  if (user) return <Navigate to={from} replace />;

  const errors = validate(mode, f);
  const shown = (k: Field) => (submitted || touched[k] ? errors[k] : undefined);

  function switchMode(m: Mode) {
    setErr(null);
    setInfo(null);
    setSubmitted(false);
    setTouched({});
    const next = new URLSearchParams(params);
    if (m === "register") next.set("mode", "register");
    else next.delete("mode");
    setParams(next);
    window.scrollTo(0, 0);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setInfo(null);
    setSubmitted(true);
    if (Object.keys(errors).length) return;
    setBusy(true);
    try {
      const email = String(f.email).trim();
      if (isLogin) {
        await login(email, String(f.password), remember);
      } else {
        const full_name = `${String(f.first_name).trim()} ${String(f.last_name).trim()}`.trim();
        await register({ email, password: String(f.password), full_name, phone: cleanPhone(String(f.phone)) || undefined });
      }
      nav(from, { replace: true });
    } catch (e2) {
      setErr(authError(e2, mode));
    } finally {
      setBusy(false);
    }
  }

  const bind = (k: Exclude<Field, "agree_terms">) => ({
    id: k,
    name: k,
    value: String(f[k]),
    error: shown(k),
    disabled: busy,
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value }),
    onBlur: () => setTouched({ ...touched, [k]: true }),
  });

  const pwType = showPw ? "text" : "password";
  const eye = <EyeButton shown={showPw} onClick={() => setShowPw(!showPw)} />;

  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-[56%_44%]">
      {/* Form side */}
      <div className="flex flex-col px-6 pb-12 pt-8 sm:px-12 lg:pl-[110px] lg:pr-12 lg:pt-9">
        <Link to="/" className="self-start text-[32px] font-semibold tracking-tight text-ink/85 transition hover:text-navy">
          TrailMatch
        </Link>

        <div className="flex flex-1 items-center py-10">
          <div className={"w-full " + (isLogin ? "max-w-[512px]" : "max-w-[640px]")}>
            <h1 className="text-4xl font-semibold tracking-tight text-ink sm:text-[44px]">{isLogin ? "Вхід" : "Реєстрація"}</h1>
            <p className="mt-4 text-base text-zinc-600">
              {isLogin
                ? "Увійдіть, щоб отримати доступ до свого акаунта TrailMatch."
                : "Давайте все налаштуємо, щоб ви мали доступ до особистого кабінету."}
            </p>

            <form onSubmit={submit} noValidate className="mt-12 space-y-6">
              {isLogin ? (
                <>
                  <Input label="Електронна пошта" type="email" autoComplete="email" inputMode="email" {...bind("email")} />
                  <Input label="Пароль" type={pwType} autoComplete="current-password" maxLength={128} right={eye} {...bind("password")} />
                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                    <Checkbox checked={remember} onChange={setRemember}>Запам'ятати мене</Checkbox>
                    <button
                      type="button"
                      onClick={() => setInfo("Відновлення пароля скоро з'явиться. Поки що зверніться, будь ласка, до нашої підтримки.")}
                      className="text-sm text-zinc-600 transition hover:text-olive"
                    >
                      Забули пароль?
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
                    <Input label="Ім'я" autoComplete="given-name" maxLength={60} {...bind("first_name")} />
                    <Input label="Прізвище" autoComplete="family-name" maxLength={60} {...bind("last_name")} />
                    <Input label="Електронна пошта" type="email" autoComplete="email" inputMode="email" {...bind("email")} />
                    <Input label="Телефон (необов'язково)" type="tel" autoComplete="tel" inputMode="tel" {...bind("phone")} />
                  </div>
                  <Input label="Пароль (мінімум 10 символів)" type={pwType} autoComplete="new-password" maxLength={128} right={eye} {...bind("password")} />
                  <Input label="Підтвердіть пароль" type={pwType} autoComplete="new-password" maxLength={128} {...bind("confirm_password")} />
                  <div className="pt-1">
                    <Checkbox checked={!!f.agree_terms} onChange={(v) => setF({ ...f, agree_terms: v })} invalid={!!shown("agree_terms")}>
                      Я погоджуюся з <a href="#" className="font-medium text-zinc-600 hover:text-olive">Умовами</a> та{" "}
                      <a href="#" className="font-medium text-zinc-600 hover:text-olive">Політикою конфіденційності</a>
                    </Checkbox>
                    {shown("agree_terms") && <p className="ml-[30px] mt-1 text-xs text-red-600">{shown("agree_terms")}</p>}
                  </div>
                </>
              )}

              {info && <p role="status" className="rounded-[4px] bg-olive-100 px-4 py-3 text-sm text-olive-600">{info}</p>}
              {err && <p role="alert" className="rounded-[4px] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{err}</p>}

              <div className="pt-4">
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-olive text-sm font-semibold text-white transition hover:bg-olive-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-olive/40 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {busy && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" aria-hidden="true" />}
                  {isLogin ? (busy ? "Входимо…" : "Увійти") : busy ? "Створюємо акаунт…" : "Створити акаунт"}
                </button>
                <p className="mt-4 text-center text-sm text-ink">
                  {isLogin ? "Немає акаунта? " : "Вже маєте акаунт? "}
                  <button type="button" onClick={() => switchMode(isLogin ? "register" : "login")} className="font-medium text-zinc-600 transition hover:text-olive">
                    {isLogin ? "Зареєструватися" : "Увійти"}
                  </button>
                </p>
              </div>
            </form>
          </div>
        </div>
      </div>

      {/* Photo side */}
      <div className="relative hidden lg:block">
        <img
          key={mode}
          src={PHOTO[mode]}
          alt=""
          aria-hidden="true"
          className="sticky top-0 h-screen w-full rounded-l-[30px] object-cover"
        />
      </div>
    </div>
  );
}
