import { useCallback, useEffect, useState } from "react";

import { fetchHealth } from "@/services/healthApi";
import type { HealthReport } from "@/types/health";

export type HealthLoadState =
  | { status: "loading" }
  | { status: "ready"; report: HealthReport }
  | { status: "error"; message: string };

interface UseHealthResult {
  state: HealthLoadState;
  reload: () => void;
}

function messageFrom(error: unknown): string {
  return error instanceof Error ? error.message : "Unable to reach the API.";
}

async function loadHealth(): Promise<Exclude<HealthLoadState, { status: "loading" }>> {
  try {
    const report = await fetchHealth();
    return { status: "ready", report };
  } catch (error: unknown) {
    return { status: "error", message: messageFrom(error) };
  }
}

export function useHealth(): UseHealthResult {
  const [state, setState] = useState<HealthLoadState>({ status: "loading" });

  const reload = useCallback(() => {
    setState({ status: "loading" });
    void loadHealth().then((next) => {
      setState(next);
    });
  }, []);

  useEffect(() => {
    // Ignore a response that arrives after the page has unmounted.
    let active = true;
    void loadHealth().then((next) => {
      if (active) {
        setState(next);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  return { state, reload };
}
