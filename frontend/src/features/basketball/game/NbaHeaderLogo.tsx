import { useEffect, useState } from "react";
import {
  NBA_HEADER_LOGO_PX,
  nbaHeaderLogoContentBounds,
  nbaHeaderLogoMaxWidthPx,
  nbaHeaderLogoRenderSize,
} from "./nbaHeaderLogoSize";

function currentMaxWidthPx(): number {
  if (typeof window === "undefined") return nbaHeaderLogoMaxWidthPx(1024);
  return nbaHeaderLogoMaxWidthPx(window.innerWidth);
}

export function NbaHeaderLogo({ url }: { url: string }) {
  const [failed, setFailed] = useState(false);
  const [maxWidthPx, setMaxWidthPx] = useState(currentMaxWidthPx);
  const [bounds, setBounds] = useState<{
    naturalWidth: number;
    naturalHeight: number;
    contentWidth: number;
    contentHeight: number;
  } | null>(null);
  const size = bounds
    ? nbaHeaderLogoRenderSize({ ...bounds, maxWidthPx })
    : { width: NBA_HEADER_LOGO_PX, height: NBA_HEADER_LOGO_PX };

  useEffect(() => {
    const onResize = () => setMaxWidthPx(currentMaxWidthPx());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  if (failed) return null;

  return (
    <img
      src={url}
      alt=""
      role="presentation"
      crossOrigin="anonymous"
      className="shrink-0 object-contain opacity-90"
      style={{ width: size.width, height: size.height }}
      onError={() => setFailed(true)}
      onLoad={(event) => {
        const image = event.currentTarget;
        const content = nbaHeaderLogoContentBounds(image);
        if (!content) return;
        setBounds({
          naturalWidth: image.naturalWidth,
          naturalHeight: image.naturalHeight,
          contentWidth: content.width,
          contentHeight: content.height,
        });
      }}
    />
  );
}
