/**
 * The season periods for the user's province (rainy, dry, cool), made by the backend's Season Check
 * Service from the usual season months. A copy is kept on the phone so the Crop Calendar can show
 * "the last saved seasons" offline, with their last-updated date (Lucid page 92). Cleared on log out.
 */
import 'expo-sqlite/localStorage/install';

import { useCallback, useEffect, useState } from 'react';

import type { SeasonPeriod } from './cropCalendar';
import { supabase } from './supabase';

const STORAGE_KEY = 'saka.seasonPeriods';

type SeasonsCopy = { userId: string; periods: SeasonPeriod[]; lastUpdated: string };

function readCopy(userId: string): SeasonsCopy | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const copy = raw ? (JSON.parse(raw) as SeasonsCopy) : null;
    return copy && copy.userId === userId ? copy : null;
  } catch {
    return null;
  }
}

export function clearSeasonPeriodsCopy() {
  localStorage.removeItem(STORAGE_KEY);
}

/** The user's province comes from their farm location (users.psgc_code -> locations.province). */
async function download(userId: string): Promise<SeasonPeriod[]> {
  const account = await supabase.from('users').select('locations(province)').eq('user_id', userId).maybeSingle();
  if (account.error) throw account.error;
  const province = (account.data?.locations as { province?: string } | null)?.province;
  if (!province) return [];
  const { data, error } = await supabase
    .from('season_periods')
    .select('season_type, start_date, end_date')
    .eq('province', province)
    .order('start_date');
  if (error) throw error;
  return (data ?? []) as SeasonPeriod[];
}

export function useSeasonPeriods(userId: string | null) {
  const [copy, setCopy] = useState<SeasonsCopy | null>(() => (userId ? readCopy(userId) : null));
  const [offline, setOffline] = useState(false);

  const refresh = useCallback(() => {
    if (!userId) return Promise.resolve();
    return download(userId)
      .then((periods) => {
        const fresh = { userId, periods, lastUpdated: new Date().toISOString() };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(fresh));
        setCopy(fresh);
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, [userId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { periods: copy?.periods ?? [], offline, lastUpdated: copy ? new Date(copy.lastUpdated) : null, refresh };
}
