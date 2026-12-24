export const NBA_HEADER_LOGO_PX = 90;
export const NBA_HEADER_LOGO_MAX_WIDTH_PX = 160;
export const NBA_HEADER_LOGO_NARROW_MAX_WIDTH_PX = 90;
export const NBA_HEADER_LOGO_NARROW_VIEWPORT_PX = 640;

export function nbaHeaderLogoMaxWidthPx(viewportWidth: number): number {
  return viewportWidth < NBA_HEADER_LOGO_NARROW_VIEWPORT_PX
    ? NBA_HEADER_LOGO_NARROW_MAX_WIDTH_PX
    : NBA_HEADER_LOGO_MAX_WIDTH_PX;
}

export function nbaHeaderLogoRenderSize({
  naturalWidth,
  naturalHeight,
  contentWidth,
  contentHeight,
  maxWidthPx = NBA_HEADER_LOGO_MAX_WIDTH_PX,
}: {
  naturalWidth: number;
  naturalHeight: number;
  contentWidth: number;
  contentHeight: number;
  maxWidthPx?: number;
}): { width: number; height: number } {
  if (
    naturalWidth <= 0 ||
    naturalHeight <= 0 ||
    contentWidth <= 0 ||
    contentHeight <= 0
  ) {
    return { width: NBA_HEADER_LOGO_PX, height: NBA_HEADER_LOGO_PX };
  }

  let height = (NBA_HEADER_LOGO_PX * naturalHeight) / contentHeight;
  let width = (height * naturalWidth) / naturalHeight;
  if (width > maxWidthPx) {
    width = maxWidthPx;
    height = (width * naturalHeight) / naturalWidth;
  }
  return { width: Math.round(width), height: Math.round(height) };
}

export function nbaHeaderLogoContentBounds(
  image: HTMLImageElement,
): { width: number; height: number } | null {
  const naturalWidth = image.naturalWidth;
  const naturalHeight = image.naturalHeight;
  if (naturalWidth <= 0 || naturalHeight <= 0) return null;

  const canvas = document.createElement("canvas");
  canvas.width = naturalWidth;
  canvas.height = naturalHeight;
  const context = canvas.getContext("2d");
  if (!context) return null;

  try {
    context.drawImage(image, 0, 0);
    const pixels = context.getImageData(0, 0, naturalWidth, naturalHeight).data;
    let minX = naturalWidth;
    let minY = naturalHeight;
    let maxX = -1;
    let maxY = -1;
    for (let y = 0; y < naturalHeight; y += 1) {
      for (let x = 0; x < naturalWidth; x += 1) {
        const alpha = pixels[(y * naturalWidth + x) * 4 + 3];
        if (alpha <= 16) continue;
        if (x < minX) minX = x;
        if (y < minY) minY = y;
        if (x > maxX) maxX = x;
        if (y > maxY) maxY = y;
      }
    }
    if (maxX < 0 || maxY < 0) return null;
    return { width: maxX - minX + 1, height: maxY - minY + 1 };
  } catch {
    return null;
  }
}
