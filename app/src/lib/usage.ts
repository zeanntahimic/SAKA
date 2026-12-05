/**
 * Send an anonymous usage event to the backend (Usage Recording Function, backend/business/usage.py).
 * It never stops the farmer: if it fails (for example offline), it is simply skipped.
 */
import { apiPost } from './api';

type UsageEvent =
  | { event_type: 'crop view' | 'save'; crop_id: number }
  | { event_type: 'search no results'; search_text: string };

export function recordUsage(event: UsageEvent): void {
  apiPost('/usage/events', event).catch(() => {});
}
