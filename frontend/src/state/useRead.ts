import { useEffect, useState } from "react";
import { ApiError } from "../api/client";
import type { ReadState } from "./decision";

export function useRead<T>(read: (signal: AbortSignal) => Promise<T>) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ read: typeof read; attempt: number; state: ReadState<T> }>();
  useEffect(() => {
    const owner = new AbortController();
    function finish(state: ReadState<T>) {
      if (!owner.signal.aborted) setResult({ read, attempt, state });
    }
    read(owner.signal).then(data => finish({ status: "ready", data }), error => finish({
      status: "error", error: error instanceof ApiError ? error : new ApiError("unavailable", "The requested data could not be loaded.")
    }));
    return () => owner.abort();
  }, [read, attempt]);
  const state: ReadState<T> = result?.read === read && result.attempt === attempt ? result.state : { status: "loading" };
  return { state, retry: () => setAttempt(n => n + 1) };
}
