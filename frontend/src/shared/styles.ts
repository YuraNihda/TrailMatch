/* Single source of truth for the TrailMatch look: light layout, navy (#092B4E) + olive (#5F6620). */

export const container = "mx-auto w-full max-w-[1252px] px-4 sm:px-6 xl:px-4";

/* ───────── Surfaces ───────── */

// Elevated white card (tour cards, booking widget)
export const card = "rounded-2xl bg-white shadow-card";

// Outlined card (reviews, FAQ, profile panels)
export const outlineCard = "rounded-2xl border border-zinc-500/70 bg-white";

// Soft panel (quiz, info tiles)
export const panel = "rounded-3xl bg-mist shadow-card";

// Back-compat names used across pages
export const glass = outlineCard;
export const glassStrong = panel;

/* ───────── Buttons ───────── */

const btnBase =
  "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition " +
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40 focus-visible:ring-offset-2 " +
  "disabled:cursor-not-allowed disabled:opacity-50";

const sizes = {
  sm: "px-4 py-2 text-xs",
  md: "px-5 py-2.5 text-sm",
  lg: "px-7 py-3 text-sm sm:text-base",
} as const;

export type BtnSize = keyof typeof sizes;

/** Navy filled — main action */
export const btnPrimary = (size: BtnSize = "lg") => `${btnBase} ${sizes[size]} bg-navy text-white hover:bg-navy-600`;

/** Olive filled — secondary brand action */
export const btnOlive = (size: BtnSize = "lg") => `${btnBase} ${sizes[size]} bg-olive text-white hover:bg-olive-600`;

/** Navy outline on white */
export const btnGhost = (size: BtnSize = "lg") =>
  `${btnBase} ${sizes[size]} border border-navy bg-white text-navy hover:bg-navy-50`;

/** White filled — on photos / dark backgrounds */
export const btnWhite = (size: BtnSize = "lg") => `${btnBase} ${sizes[size]} bg-white text-ink hover:bg-mist`;

/** White outline — on dark backgrounds */
export const btnWhiteOutline = (size: BtnSize = "lg") =>
  `${btnBase} ${sizes[size]} border border-white text-white hover:bg-white/10`;

/* ───────── Inputs ───────── */

export const inputCls =
  "w-full rounded-lg border border-zinc-500 bg-white px-3 py-2.5 text-sm text-ink placeholder-zinc-400 transition " +
  "focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20 " +
  "disabled:cursor-not-allowed disabled:bg-zinc-50 disabled:text-zinc-500";

export const fieldCls = "mt-1.5 " + inputCls;

export const labelCls = "text-xs font-bold text-ink";

/* ───────── Small pieces ───────── */

export const alertCls = "rounded-xl border border-red-300 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-800";

export const linkAccent = "text-sm font-semibold text-ink hover:text-navy";

export const eyebrow = "text-xs font-bold uppercase tracking-[0.14em] text-zinc-600";
