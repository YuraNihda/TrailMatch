import { container } from "./styles";
import { IMG, StarIcon } from "./tm";

export { Notice } from "./tm";

export const NO_PHOTO = IMG.tourHero;

export function PageShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-[60vh] bg-white text-ink">
      <div className={container + " py-16"}>{children}</div>
    </div>
  );
}

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return <h2 className="mb-6 text-2xl font-bold tracking-tight text-ink sm:text-[32px]">{children}</h2>;
}

export const Star = ({ filled }: { filled: boolean }) => <StarIcon filled={filled} size={18} />;

export const CheckIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" className="mt-0.5 shrink-0 text-olive" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg>
);

export const ChevronIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="shrink-0 transition-transform group-open:rotate-180" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
);
