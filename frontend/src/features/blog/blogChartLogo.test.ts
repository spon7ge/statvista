import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { inflateSync } from "node:zlib";
import { describe, expect, it } from "vitest";

const CHARTS = [
  "01-grimes-run.png",
  "02-hot-and-cold.png",
  "03-hit-rate.png",
  "04-what-carries-over.png",
  "05-hot-right-now.png",
] as const;

const assetDir = resolve(
  dirname(fileURLToPath(import.meta.url)),
  "../../assets/blog/hot-last-five",
);

type RgbImage = {
  width: number;
  height: number;
  pixels: Buffer;
};

function paeth(a: number, b: number, c: number): number {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  if (pa <= pb && pa <= pc) return a;
  if (pb <= pc) return b;
  return c;
}

function readRgbPng(path: string): RgbImage {
  const buf = readFileSync(path);
  if (buf.subarray(0, 8).toString("hex") !== "89504e470d0a1a0a") {
    throw new Error(`${path} is not a PNG`);
  }

  let offset = 8;
  let width = 0;
  let height = 0;
  const idat: Buffer[] = [];

  while (offset < buf.length) {
    const length = buf.readUInt32BE(offset);
    const type = buf.subarray(offset + 4, offset + 8).toString("ascii");
    const data = buf.subarray(offset + 8, offset + 8 + length);
    if (type === "IHDR") {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      if (data[8] !== 8 || data[9] !== 2) {
        throw new Error(`${path} must be 8-bit RGB`);
      }
    } else if (type === "IDAT") {
      idat.push(data);
    } else if (type === "IEND") {
      break;
    }
    offset += 12 + length;
  }

  const inflated = inflateSync(Buffer.concat(idat));
  const stride = width * 3;
  const pixels = Buffer.alloc(height * stride);
  let src = 0;
  for (let y = 0; y < height; y += 1) {
    const filter = inflated[src];
    src += 1;
    for (let x = 0; x < stride; x += 1) {
      const raw = inflated[src + x];
      const left = x >= 3 ? pixels[y * stride + x - 3] : 0;
      const up = y > 0 ? pixels[(y - 1) * stride + x] : 0;
      const upLeft = y > 0 && x >= 3 ? pixels[(y - 1) * stride + x - 3] : 0;
      let value = raw;
      if (filter === 1) value = (raw + left) & 255;
      else if (filter === 2) value = (raw + up) & 255;
      else if (filter === 3) value = (raw + Math.floor((left + up) / 2)) & 255;
      else if (filter === 4) value = (raw + paeth(left, up, upLeft)) & 255;
      else if (filter !== 0) {
        throw new Error(`${path} uses unsupported PNG filter ${filter}`);
      }
      pixels[y * stride + x] = value;
    }
    src += stride;
  }

  return { width, height, pixels };
}

function goldSpan(image: RgbImage): { count: number; ySpan: number } {
  const { width, height, pixels } = image;
  let minY = height;
  let maxY = 0;
  let count = 0;
  for (let y = height - 80; y < height; y += 1) {
    for (let x = width - 360; x < width; x += 1) {
      const i = (y * width + x) * 3;
      const r = pixels[i];
      const g = pixels[i + 1];
      const b = pixels[i + 2];
      if (r > 200 && g > 140 && g < 200 && b < 90) {
        count += 1;
        minY = Math.min(minY, y);
        maxY = Math.max(maxY, y);
      }
    }
  }
  return { count, ySpan: count === 0 ? 0 : maxY - minY + 1 };
}

describe("blog chart watermarks", () => {
  it("uses the peak mark instead of the old three-bar logo", () => {
    for (const name of CHARTS) {
      const image = readRgbPng(resolve(assetDir, name));
      const gold = goldSpan(image);
      expect(gold.count, name).toBeGreaterThan(20);
      expect(gold.ySpan, name).toBeLessThan(20);
    }
  });
});
