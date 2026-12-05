/**
 * How many alerts arrived since the user last opened the Alerts screen (the red count on the bell).
 * The time of the last visit is kept on this phone, per account; the database has no "opened" field yet.
 */
import 'expo-sqlite/localStorage/install';

import { supabase } from './supabase';

const STORAGE_KEY = 'saka.alertsSeenAt';

function seenAt(userId: string): string | null {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') as { userId: string; at: string } | null;
    return saved && saved.userId === userId ? saved.at : null;
  } catch {
    return null;
  }
}

/** Called when the Alerts screen is opened: everything up to now counts as seen. */
export function markAlertsSeen(userId: string) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ userId, at: new Date().toISOString() }));
}

export function clearAlertsSeen() {
  localStorage.removeItem(STORAGE_KEY);
}

/** New alerts since the last visit (all of them if Alerts was never opened on this phone). 0 when offline. */
export async function countNewAlerts(userId: string): Promise<number> {
  let query = supabase
    .from('notifications')
    .select('notification_id', { count: 'exact', head: true })
    .eq('user_id', userId)
    .eq('status', 'Sent');
  const since = seenAt(userId);
  if (since) query = query.gt('send_time', since);
  const { count, error } = await query;
  return error ? 0 : (count ?? 0);
}
