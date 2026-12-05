/**
 * Saved Crops Function (UC3, CLAUDE.md section 5 "Saved Crops").
 *
 *  - A crop can be saved once (the button then shows "Saved"); unsave anytime.
 *  - Saving follows the user's offline_setting: 'Ask me each time' (default), 'Always save offline',
 *    'Never save offline'. The choice is stored in saved_crops.available_offline.
 *  - Hidden crops stay in the list and show "No longer available".
 *  - The list is kept on the phone so it can be shown offline.
 *
 * Simple reads and saves go straight to Supabase; the database rules (RLS) only allow a user's own rows.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import type { Crop } from '@/lib/cropSearch';
import {
  readSavedCropsCopy,
  writeSavedCropsCopy,
  type SavedCrop,
  type SavedCropsCopy,
} from '@/lib/savedCropsCopy';
import { supabase } from '@/lib/supabase';
import { recordUsage } from '@/lib/usage';

import { useSession } from './session';

export type SaveResult = 'saved' | 'already saved' | 'offline' | 'failed';

/** True when Supabase could not be reached at all (no internet). */
function isNetworkError(error: { message?: string } | null): boolean {
  return !!error?.message && /network request failed|failed to fetch/i.test(error.message);
}

type SavedCrops = {
  items: SavedCrop[];
  loading: boolean;
  offline: boolean; // the list could not be refreshed, so the copy on the phone is shown
  lastUpdated: Date | null;
  isSaved: (cropId: number) => boolean;
  save: (cropId: number, availableOffline: boolean) => Promise<SaveResult>;
  unsave: (cropId: number) => Promise<SaveResult>;
  refresh: () => Promise<void>;
};

const SavedCropsContext = createContext<SavedCrops | null>(null);

type Row = Omit<SavedCrop, 'crop'> & { crops: Crop | null };

function toSavedCrop({ crops, ...rest }: Row): SavedCrop {
  return { ...rest, crop: crops };
}

export function SavedCropsProvider({ children }: { children: ReactNode }) {
  const { userId } = useSession();
  const [latest, setLatest] = useState<SavedCropsCopy | null>(null);
  const [offline, setOffline] = useState(false);

  // The list for the person logged in now: the newest download, else the copy on the phone.
  // A guest (or another account) never sees someone else's list.
  const copy = useMemo(
    () => (!userId ? null : latest?.userId === userId ? latest : readSavedCropsCopy(userId)),
    [userId, latest],
  );
  const items = useMemo(() => copy?.items ?? [], [copy]);

  const refresh = useCallback((): Promise<void> => {
    if (!userId) return Promise.resolve();
    // "crops(*)" brings each saved crop's details. A hidden crop is still readable here because
    // the user saved it (the "read crops" rule in supabase/migrations/*_grants.sql).
    return Promise.resolve(
      supabase
        .from('saved_crops')
        .select('saved_id, crop_id, saved_at, available_offline, crops(*)')
        .eq('user_id', userId)
        .order('saved_at', { ascending: false }),
    ).then(({ data, error }) => {
      if (error) {
        setOffline(true);
      } else {
        setLatest(writeSavedCropsCopy(userId, (data as unknown as Row[]).map(toSavedCrop)));
        setOffline(false);
      }
    });
  }, [userId]);

  // Download the list whenever someone logs in.
  useEffect(() => {
    refresh();
  }, [refresh]);

  const isSaved = useCallback((cropId: number) => items.some((item) => item.crop_id === cropId), [items]);

  async function save(cropId: number, availableOffline: boolean): Promise<SaveResult> {
    if (!userId) return 'failed';
    const { error } = await supabase
      .from('saved_crops')
      .insert({ user_id: userId, crop_id: cropId, available_offline: availableOffline });
    if (error) {
      // 23505 = this crop is already saved (the table allows each crop once per user).
      if (error.code === '23505') {
        await refresh();
        return 'already saved';
      }
      return isNetworkError(error) ? 'offline' : 'failed';
    }
    recordUsage({ event_type: 'save', crop_id: cropId });
    await refresh();
    return 'saved';
  }

  async function unsave(cropId: number): Promise<SaveResult> {
    if (!userId) return 'failed';
    const { error } = await supabase.from('saved_crops').delete().eq('user_id', userId).eq('crop_id', cropId);
    if (error) return isNetworkError(error) ? 'offline' : 'failed';
    // Remove it from the list on screen right away, then refresh from the database.
    setLatest(writeSavedCropsCopy(userId, items.filter((item) => item.crop_id !== cropId)));
    await refresh();
    return 'saved';
  }

  return (
    <SavedCropsContext.Provider
      value={{
        items,
        loading: !!userId && copy === null && !offline, // nothing to show yet
        offline,
        lastUpdated: copy ? new Date(copy.lastUpdated) : null,
        isSaved,
        save,
        unsave,
        refresh,
      }}>
      {children}
    </SavedCropsContext.Provider>
  );
}

export function useSavedCrops(): SavedCrops {
  const saved = useContext(SavedCropsContext);
  if (!saved) throw new Error('useSavedCrops must be used inside <SavedCropsProvider>');
  return saved;
}
