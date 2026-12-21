import { Link } from "react-router-dom";

/** TrailMatch brand: mountain mark + wordmark. */
export function Logo({ onClick, className = "", size = 36 }: { onClick?: () => void; className?: string; size?: number }) {
  return (
    <Link
      to="/"
      onClick={onClick}
      aria-label="TrailMatch, на головну"
      className={"inline-flex items-center gap-2.5 font-semibold tracking-tight text-ink/85 transition hover:text-navy " + className}
    >
      <img src="/img/logo.png" alt="" aria-hidden="true" height={size} style={{ height: size, width: "auto" }} />
      <span>TrailMatch</span>
    </Link>
  );
}
