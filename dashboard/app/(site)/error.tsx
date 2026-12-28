"use client";
import { Trouble } from "@/components/Loaded";

export default function Failed({ error, reset }: { error: Error; reset: () => void }) {
  return <Trouble error={error} again={reset} />;
}
