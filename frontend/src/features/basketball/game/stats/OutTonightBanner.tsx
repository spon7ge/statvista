export function OutTonightBanner({ names }: { names: string[] }) {
  if (names.length === 0) return null;
  return (
    <p data-testid="out-tonight" className="text-[14px] text-c3">
      Out tonight: {names.join(", ")}
    </p>
  );
}
