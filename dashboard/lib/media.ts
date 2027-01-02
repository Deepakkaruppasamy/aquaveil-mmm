// The channels and the media inputs: one name and one colour everywhere.
// Google Ads is one channel. The model keeps its three ad types apart, because each has its own spend.
export const MEDIA = {
  google_ads: ["Google Ads", "#2a78d6"], meta_facebook: ["Facebook", "#4a3aa7"], meta_instagram: ["Instagram", "#e34948"], google_display_video: ["YouTube", "#1baa7a"],
  tv: ["TV*", "#0f8aa3"], outdoor: ["Outdoor*", "#8c9a2b"], sampling: ["Sampling*", "#c77b3a"],
  google_shopping: ["Shopping ads", "#2a78d6"], google_search: ["Search ads", "#7fb0ea"], google_pmax: ["PMax campaign", "#66777f"],
} as const;
export type MediaId = keyof typeof MEDIA;
/** The ad types inside Google Ads. */
export const GOOGLE = ["google_shopping", "google_search", "google_pmax"] as const satisfies MediaId[];
export const CHANNEL_IDS = (Object.keys(MEDIA) as MediaId[]).filter((id) => !(GOOGLE as readonly MediaId[]).includes(id));
export const COLOR: Record<string, string> = Object.fromEntries(Object.values(MEDIA));
export const MAIN = MEDIA.google_ads[1], SECOND = "#eda100";
export const nameOf = (id: MediaId): string => MEDIA[id][0];
export const colorOf = (id: MediaId): string => MEDIA[id][1];
export const isGoogle = (id: MediaId) => (GOOGLE as readonly MediaId[]).includes(id);
/** The ad types of Google Ads out of a list, always in the same order. */
export const googleOf = <T extends { media: MediaId }>(list: T[]) => GOOGLE.map((id) => list.find((m) => m.media === id)!);
export const CREATED = "* Data created for this project.";
