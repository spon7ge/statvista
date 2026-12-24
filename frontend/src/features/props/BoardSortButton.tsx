import { useRef, useState } from "react";
import { createPortal } from "react-dom";

const HINTS: Record<string, string> = {
  fp: "Fair Probability",
  ip: "Implied Probability",
  avg: "Season average for this stat",
};

export function boardColumnHint(key: string): string | undefined {
  return HINTS[key];
}

export function BoardSortButton({
  label,
  hint,
  className,
  onClick,
}: {
  label: string;
  hint?: string;
  className: string;
  onClick: () => void;
}) {
  const ref = useRef<HTMLButtonElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  function show() {
    if (!hint) return;
    const rect = ref.current?.getBoundingClientRect();
    if (rect) setPos({ top: rect.bottom + 4, left: rect.left });
  }

  return (
    <>
      <button
        ref={ref}
        type="button"
        onClick={onClick}
        onMouseEnter={show}
        onMouseLeave={() => setPos(null)}
        onFocus={show}
        onBlur={() => setPos(null)}
        className={className}
      >
        {label}
      </button>
      {pos && hint
        ? createPortal(
            <div
              role="tooltip"
              className="shell-box pointer-events-none fixed z-50 px-2.5 py-1.5 text-[12px] font-medium normal-case tracking-normal text-c4 shadow-lg"
              style={{ top: pos.top, left: pos.left }}
            >
              {hint}
            </div>,
            document.body,
          )
        : null}
    </>
  );
}
