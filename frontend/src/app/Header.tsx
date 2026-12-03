import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { REGIONS } from "../shared/regions";
import { btnGhost, btnPrimary } from "../shared/styles";
import { ArrowRight, ChevronDown } from "../shared/tm";

const NAV = [
  { to: "/tours", label: "Тури" },
  { to: "/quiz", label: "Квіз" },
  { to: "/#how", label: "Як це працює" },
  { to: "/#faq", label: "FAQ" },
];

const navCls = ({ isActive }: { isActive: boolean }) =>
  "text-sm transition hover:text-navy " + (isActive ? "font-semibold text-navy" : "text-ink/80");

// Hash links (/#faq) are plain links: NavLink would mark them all active on the home page.
function NavItem({ to, label, onClick }: { to: string; label: string; onClick?: () => void }) {
  return to.includes("#") ? (
    <Link to={to} onClick={onClick} className={navCls({ isActive: false })}>{label}</Link>
  ) : (
    <NavLink to={to} onClick={onClick} className={navCls}>{label}</NavLink>
  );
}

function CityMenu({ onPick }: { onPick?: () => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  const region = new URLSearchParams(useLocation().search).get("region");

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  const pick = (r: string) => {
    setOpen(false);
    onPick?.();
    nav(r ? `/tours?region=${encodeURIComponent(r)}` : "/tours");
  };

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="inline-flex items-center gap-1 text-sm font-medium text-navy transition hover:opacity-80"
      >
        <span className="max-w-[120px] truncate">{region || "Місто"}</span>
        <ChevronDown size={16} className={"transition " + (open ? "rotate-180" : "")} />
      </button>
      {open && (
        <ul role="listbox" className="absolute right-0 z-50 mt-3 max-h-80 w-64 overflow-auto rounded-2xl bg-white p-2 shadow-card">
          {["", ...REGIONS].map((r) => (
            <li key={r || "all"}>
              <button
                type="button"
                role="option"
                aria-selected={(region ?? "") === r}
                onClick={() => pick(r)}
                className={
                  "w-full rounded-xl px-3 py-2 text-left text-sm transition hover:bg-mist " +
                  ((region ?? "") === r ? "font-semibold text-navy" : "text-ink")
                }
              >
                {r || "Усі регіони"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Header() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  return (
    <header className="sticky top-0 z-40 border-b border-white/40 bg-white/75 shadow-[0_2px_8px_rgba(0,0,0,0.12)] backdrop-blur-md">
      <div className="mx-auto flex h-16 w-full max-w-[1252px] items-center justify-between gap-4 px-4 sm:px-6 md:h-20 xl:px-4">
        <Link to="/" onClick={close} className="text-2xl font-semibold tracking-tight text-ink/85 transition hover:text-navy sm:text-[28px]">
          TrailMatch
        </Link>

        <nav className="hidden items-center gap-6 lg:flex" aria-label="Основна навігація">
          {NAV.map((n) => <NavItem key={n.to} {...n} />)}
        </nav>

        <div className="hidden items-center gap-3 md:flex">
          <CityMenu />
          <Link to={user ? "/profile" : "/login"} className={btnGhost("sm") + " px-4"}>
            {user ? "Профіль" : "Увійти"}
          </Link>
          <Link to="/quiz" className={btnPrimary("sm") + " px-5"}>
            Пройти квіз <ArrowRight />
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          aria-label={open ? "Закрити меню" : "Відкрити меню"}
          className="flex h-10 w-10 items-center justify-center rounded-full border border-navy text-navy md:hidden"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            {open ? <path d="M6 6l12 12M18 6 6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
          </svg>
        </button>
      </div>

      {open && (
        <div className="border-t border-zinc-200 bg-white px-4 pb-5 pt-3 md:hidden">
          <nav className="flex flex-col gap-3" aria-label="Мобільна навігація">
            {NAV.map((n) => <NavItem key={n.to} {...n} onClick={close} />)}
            <CityMenu onPick={close} />
          </nav>
          <div className="mt-5 flex flex-col gap-3">
            <Link to={user ? "/profile" : "/login"} onClick={close} className={btnGhost("md")}>
              {user ? "Профіль" : "Увійти"}
            </Link>
            <Link to="/quiz" onClick={close} className={btnPrimary("md")}>Пройти квіз <ArrowRight /></Link>
          </div>
        </div>
      )}
    </header>
  );
}
