import { Brand } from "@/components/Brand";
import { Go } from "@/components/Go";

export const metadata = { title: "Page not found" };

export default function NotFound() {
  return <><header className="top"><Brand /></header>
    <main id="main" tabIndex={-1}><div className="trouble"><h1>There is no page at this address</h1><p>The address may be old, or it has a typing mistake.</p><Go className="cap" href="/summary">Open the summary</Go></div></main></>;
}
