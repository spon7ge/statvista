import { CHROME_PAGE_X, CHROME_TITLE_TOP } from "@/app/layouts/chrome";
import { AboutContent } from "@/features/about/AboutContent";

export function AboutPage() {
  return (
    <div className="space-y-0 pb-8">
      <section
        className={`max-w-6xl pb-16 sm:pb-20 ${CHROME_PAGE_X} ${CHROME_TITLE_TOP}`}
      >
        <AboutContent />
      </section>
    </div>
  );
}
