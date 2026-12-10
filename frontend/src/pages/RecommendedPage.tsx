import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router-dom";
import { request } from "../api/client";
import type { Recommendations } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { btnGhost, btnPrimary, container } from "../shared/styles";
import { ArrowRight, CardGrid, CardSkeletons, Notice, QuizCta, SectionHead, TourCard } from "../shared/tm";
import { ErrorBox } from "../shared/ui";

export function RecommendedPage() {
  const { user } = useAuth();
  const fresh = (useLocation().state as { result?: Recommendations } | null)?.result;
  // Page refresh loses router state: fall back to the saved result (needs login + consent).
  const saved = useQuery({
    queryKey: ["recommendations"],
    queryFn: () => request<Recommendations>("/recommendations"),
    enabled: !fresh && !!user?.personalization_consent,
    retry: false,
  });
  const data = fresh ?? saved.data;
  const loading = !fresh && saved.isPending && !!user?.personalization_consent;

  return (
    <div className="bg-white">
      <section className="py-12 sm:py-16">
        <div className={container}>
          <SectionHead title="Підібрано для вас" text="Тури, що найкраще підходять під ваші відповіді у квізі." />

          {data?.is_mock && (
            <p role="note" className="mx-auto mt-6 max-w-2xl rounded-xl border border-amber-300 bg-amber-50 p-3 text-center text-sm text-amber-900">
              Тестовий режим: це демонстраційний підбір, а не реальна рекомендація.
            </p>
          )}

          {data?.fallback === "low_confidence" && (
            <p role="status" className="mx-auto mt-6 max-w-2xl rounded-xl border border-sky-200 bg-sky-50 p-3 text-center text-sm text-sky-900">
              Ми не впевнені, що якийсь тур точно під вас. Показуємо популярні посильні тури — уточніть відповіді
              у квізі (бюджет, тривалість, інтереси), щоб отримати персональний підбір.
            </p>
          )}

          <div className="mt-10">
            {loading && <CardSkeletons />}
            {saved.isError && !fresh && <ErrorBox error={saved.error} onRetry={() => saved.refetch()} />}
            {!loading && !data && !saved.isError && (
              <Notice action={<Link to="/quiz" className={btnPrimary("md")}>Пройти квіз <ArrowRight /></Link>}>
                Пройдіть квіз, щоб отримати персональні рекомендації.
              </Notice>
            )}
            {data && data.items.length === 0 && (
              <Notice action={<Link to="/tours" className={btnGhost("md")}>Усі тури</Link>}>
                Під ваші умови нічого не знайшлося. Спробуйте змінити бюджет або перегляньте всі тури.
              </Notice>
            )}
            {data && data.items.length > 0 && (
              <CardGrid>
                {data.items.map((i) => (
                  <div key={i.card.departure_id} className="flex flex-col gap-3">
                    <TourCard c={i.card} recommended />
                    {i.reasons.length > 0 && data.fallback !== "low_confidence" && (
                      <p className="px-2 text-xs leading-relaxed text-zinc-600">
                        <b className="text-olive">Чому саме цей тур:</b> {i.reasons.join("; ")}
                      </p>
                    )}
                  </div>
                ))}
              </CardGrid>
            )}
          </div>

          <div className="mt-12 flex flex-wrap justify-center gap-3">
            <Link to="/quiz" className={btnPrimary("md")}>Пройти квіз знову</Link>
            <Link to="/tours" className={btnGhost("md")}>Усі тури</Link>
          </div>
        </div>
      </section>
      <QuizCta tone="olive" />
    </div>
  );
}
