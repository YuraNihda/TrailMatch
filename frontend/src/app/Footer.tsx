import { Link } from "react-router-dom";

const social =
  "flex h-8 w-8 items-center justify-center rounded-md bg-mist text-ink transition hover:bg-navy hover:text-white " +
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40";

const linkCls = "text-sm text-ink/80 transition hover:text-navy";

export function Footer() {
  return (
    <footer className="bg-white">
      <div className="mx-auto flex w-full max-w-[1252px] flex-col items-center justify-between gap-6 px-4 py-10 sm:px-6 md:flex-row xl:px-4">
        <Link to="/" className="text-2xl font-semibold tracking-tight text-ink/85 transition hover:text-navy sm:text-[28px]">
          TrailMatch
        </Link>

        <nav className="flex flex-wrap items-center justify-center gap-x-7 gap-y-2" aria-label="Футер">
          <Link to="/tours" className={linkCls}>Тури</Link>
          <Link to="/quiz" className={linkCls}>Квіз</Link>
          <Link to="/profile" className={linkCls}>Профіль</Link>
          <Link to="/#faq" className={linkCls}>FAQ</Link>
        </nav>

        <div className="flex items-center gap-3">
          <a href="#" aria-label="Facebook" className={social}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M14 8V6.5c0-.7.2-1 1.2-1H17V2.2C16.6 2.15 15.5 2 14.3 2 11.7 2 10 3.6 10 6.3V8H7v3.5h3V22h4V11.5h2.8L17.3 8H14z" /></svg>
          </a>
          <a href="#" aria-label="Twitter" className={social}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M22 5.8c-.7.3-1.5.5-2.4.6.9-.5 1.5-1.3 1.8-2.3-.8.5-1.7.8-2.6 1a4.1 4.1 0 0 0-7 3.7A11.6 11.6 0 0 1 3.4 4.6a4.1 4.1 0 0 0 1.3 5.5c-.7 0-1.3-.2-1.9-.5 0 2 1.4 3.7 3.3 4.1-.6.2-1.2.2-1.9.1.5 1.6 2 2.8 3.8 2.9A8.3 8.3 0 0 1 2 18.4 11.7 11.7 0 0 0 8.3 20c7.5 0 11.7-6.3 11.7-11.7v-.5c.8-.6 1.5-1.3 2-2z" /></svg>
          </a>
          <a href="#" aria-label="Instagram" className={social}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" /><circle cx="12" cy="12" r="4" /><circle cx="17.5" cy="6.5" r=".8" fill="currentColor" /></svg>
          </a>
          <a href="#" aria-label="LinkedIn" className={social}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9.5h4V21H3zM9.5 9.5h3.8v1.6h.1c.5-1 1.8-2 3.8-2 4 0 4.8 2.6 4.8 6V21h-4v-5.1c0-1.2 0-2.8-1.7-2.8s-2 1.3-2 2.7V21h-4z" /></svg>
          </a>
        </div>
      </div>
      <div className="border-t border-zinc-100 py-4 text-center text-xs text-zinc-500">
        © {new Date().getFullYear()} TrailMatch. Усі права захищені.
      </div>
    </footer>
  );
}
