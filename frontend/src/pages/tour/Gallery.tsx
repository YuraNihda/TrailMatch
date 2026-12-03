import { IMG } from "../../shared/tm";

/** Full-width strip of tour photos (falls back to brand photos). */
export function Gallery({ photos, title }: { photos: string[]; title: string }) {
  const list = (photos.length ? photos : IMG.insta).slice(0, 4);
  return (
    <section aria-label={`Фото: ${title}`} className="grid grid-cols-2 sm:grid-cols-4">
      {list.map((src, i) => (
        <a key={src + i} href={src} target="_blank" rel="noreferrer" className="group block aspect-square overflow-hidden">
          <img src={src} alt="" loading="lazy" className="h-full w-full object-cover transition duration-500 group-hover:scale-105" />
        </a>
      ))}
    </section>
  );
}
