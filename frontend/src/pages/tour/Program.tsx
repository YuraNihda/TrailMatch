import { useState } from "react";
import type { TourDetail } from "../../api/types";
import { CloseIcon, Notice, PlusIcon } from "../../shared/tm";

export function Program({ program }: { program: TourDetail["program"] }) {
  const [open, setOpen] = useState<number | null>(program[0]?.day ?? null);
  if (program.length === 0) return <Notice>Програма скоро з'явиться.</Notice>;

  return (
    <ol className="divide-y divide-zinc-300">
      {program.map((d) => {
        const isOpen = open === d.day;
        return (
          <li key={d.day} className="py-8 first:pt-0">
            <button
              type="button"
              aria-expanded={isOpen}
              onClick={() => setOpen(isOpen ? null : d.day)}
              className="flex w-full items-start gap-6 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-navy/40 sm:gap-12"
            >
              <span className="w-12 shrink-0 text-3xl font-semibold text-ink sm:text-4xl">{String(d.day).padStart(2, "0")}</span>
              <span className="flex-1 pt-1 text-lg font-semibold leading-snug text-ink sm:text-[22px]">
                День {d.day}: {d.title}
              </span>
              <span className="pt-1 text-zinc-600">{isOpen ? <CloseIcon size={28} /> : <PlusIcon size={28} />}</span>
            </button>
            {isOpen && d.description && (
              <p className="mt-4 whitespace-pre-line pl-[72px] pr-10 text-sm leading-relaxed text-zinc-600 sm:pl-24">{d.description}</p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
