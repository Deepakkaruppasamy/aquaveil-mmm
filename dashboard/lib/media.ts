// The media inputs: one name and one colour everywhere.
export const MEDIA = {
  google_shopping: ["Shopping", "#2a78d6"], google_pmax: ["PMax (campaign)", "#66777f"], meta_facebook: ["Facebook", "#4a3aa7"],
  meta_instagram: ["Instagram", "#e34948"], google_search: ["Search", "#eda100"], google_display_video: ["YouTube", "#1baa7a"],
  tv: ["TV*", "#0f8aa3"], outdoor: ["Outdoor*", "#0f8aa3"], sampling: ["Sampling*", "#0f8aa3"],
} as const;
export type MediaId = keyof typeof MEDIA;
export const MEDIA_IDS = Object.keys(MEDIA) as MediaId[];
export const COLOR: Record<string, string> = Object.fromEntries(Object.values(MEDIA));
export const nameOf = (id: MediaId): string => MEDIA[id][0];
export const colorOf = (id: MediaId): string => MEDIA[id][1];
export const isSyn = (name: string) => name.endsWith("*");
export const SYN = "* synthetic (made-up) data, drawn with stripes. Do not use it for a real decision.";
