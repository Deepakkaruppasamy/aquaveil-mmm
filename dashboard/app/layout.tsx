import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Arrival } from "@/components/Go";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Aquaveil spend planner", template: "%s, Aquaveil" },
  description: "What each ad channel adds to Aquaveil's sales, and the best spend plan for any budget.",
};
export const viewport: Viewport = { themeColor: "#07364a" };

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en-IN" data-scroll-behavior="smooth"><body>
    <a className="skip" href="#main">Skip to content</a>
    {children}
    <div id="bubble" className="tip" role="status" hidden suppressHydrationWarning />
    <Arrival />
    <noscript>This dashboard needs JavaScript. The same results are in docs/planner/planner_report.md.</noscript>
  </body></html>;
}
