"use client";
import type { ReactNode } from "react";
import { ApiError, useLoad } from "@/lib/api";

export function Trouble({ error, again }: { error: Error; again: () => void }) {
  const api = error instanceof ApiError;
  return <div className="trouble" role="alert">
    <h2>{api ? "The numbers could not be loaded" : "This page could not be shown"}</h2><p>{error.message}</p>
    {api && <><p>Start the API in the project folder, then try again:</p><code>python -m uvicorn api.main:app</code></>}
    <button className="cap" type="button" onClick={again}>Try again</button>
  </div>;
}
/** Shows its children when the numbers have come from the API. */
export function Loaded<T>({ load, children }: { load: () => Promise<T>; children: (data: T) => ReactNode }) {
  const { data, error, again } = useLoad(load);
  if (error) return <Trouble error={error} again={again} />;
  return data === undefined ? <p className="wait" role="status">Loading the numbers</p> : children(data);
}
