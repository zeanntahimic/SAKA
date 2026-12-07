import { useEffect, useState } from 'react';

/** Whole seconds left until `until` (0 when it has passed). Updates every second. */
export function useCountdown(until: Date | null): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!until) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [until]);

  if (!until) return 0;
  return Math.max(0, Math.ceil((until.getTime() - now) / 1000));
}

/** 75 -> "1:15" */
export function formatSeconds(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}
