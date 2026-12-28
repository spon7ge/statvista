import {
  CHROME_PAGE_X,
  CHROME_STICKY_HEAD,
  CHROME_TITLE_TOP,
} from "@/app/layouts/chrome";

export function SimulationsPage() {
  return (
    <div className="space-y-0 overflow-x-clip pb-8">
      <section className={`max-w-6xl space-y-4 pb-16 sm:pb-20 ${CHROME_PAGE_X}`}>
        <div
          data-testid="simulations-header"
          className={`flex flex-col gap-4 ${CHROME_STICKY_HEAD} ${CHROME_TITLE_TOP}`}
        >
          <div className="chrome-title-row">
            <h1 className="chrome-title">Simulations</h1>
          </div>
        </div>
        <p>Coming soon</p>
      </section>
    </div>
  );
}
