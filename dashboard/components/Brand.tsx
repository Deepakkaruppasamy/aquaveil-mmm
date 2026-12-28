import { Go } from "./Go";

export function Brand() {
  return <Go className="brand" href="/">
    <svg viewBox="0 0 34 34" aria-hidden="true"><rect width="34" height="34" rx="10" fill="#58cbe4" /><path d="M17 5c5.4 6.4 8.4 10.7 8.4 15a8.4 8.4 0 0 1-16.8 0C8.6 15.7 11.6 11.4 17 5z" fill="#07364a" /><circle cx="13.8" cy="21" r="2.7" fill="#fff" /></svg>
    <span>Aquaveil<small>Media mix and spend planner</small></span>
  </Go>;
}
