import { useState } from "react";

const STORAGE_KEY = "statvista.prop-side";

export type PropSide = "over" | "under";

export function readPropSide(): PropSide {
  try {
    return localStorage.getItem(STORAGE_KEY) === "under" ? "under" : "over";
  } catch {
    return "over";
  }
}

export function usePropSide(): [PropSide, (side: PropSide) => void] {
  const [side, setSide] = useState<PropSide>(readPropSide);
  function update(next: PropSide) {
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode can reject storage. The toggle still applies on this page.
    }
    setSide(next);
  }
  return [side, update];
}
