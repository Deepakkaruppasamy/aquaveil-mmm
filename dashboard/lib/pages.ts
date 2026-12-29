import type { IconName } from "./icons";

export const PAGES: { id: string; title: string; icon: IconName }[] = [
  { id: "summary", title: "Summary", icon: "home" },
  { id: "contribution", title: "What each channel adds", icon: "layers" },
  { id: "returns", title: "Return on ₹1", icon: "coins" },
  { id: "response", title: "Carry-over and saturation", icon: "drop2" },
  { id: "planner", title: "Plan next year", icon: "bottle" },
  { id: "try", title: "Try your own split", icon: "sliders" },
  { id: "proof", title: "Can we trust it?", icon: "check" },
  { id: "monitor", title: "Model health", icon: "pulse" },
  { id: "sales", title: "Sales data (EDA)", icon: "chart" },
  { id: "architecture", title: "Architecture", icon: "pipes" },
  { id: "project", title: "How it was built", icon: "book" },
];
export const GROUPS = [{ title: "The decision", pages: PAGES.slice(0, 7) }, { title: "Behind it", pages: PAGES.slice(7) }];
export const page = (id: string) => PAGES.find((p) => p.id === id)!;
/** The title in the browser tab. */
export const meta = (id: string) => ({ title: page(id).title });
export const REPO = "https://github.com/Deepakkaruppasamy/aquaveil-mmm/blob/main/";
