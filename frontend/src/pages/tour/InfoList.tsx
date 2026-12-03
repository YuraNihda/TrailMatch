/** Side list on the tour page (title + scrollable list with a navy scrollbar). */
export function InfoList({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div>
      <h3 className="mb-3 text-2xl font-bold tracking-tight text-ink">{title}</h3>
      <ul className="tm-scroll max-h-44 space-y-2 overflow-y-auto pr-4 text-[13px] leading-relaxed text-zinc-600">
        {items.map((i, n) => <li key={n}>{i}</li>)}
      </ul>
    </div>
  );
}
