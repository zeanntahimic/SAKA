/**
 * My Crops Tracking Function, app side (UC4). Reads the user's entries from Supabase (RLS: own rows only)
 * and keeps a copy on the phone. Every change goes through the backend (backend/business/my_crops.py),
 * which works out the harvest dates and records the usage events.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { ApiError, apiDelete, apiPatch, apiPost } from '@/lib/api';
import type { Crop } from '@/lib/cropSearch';
import type { IsoDate } from '@/lib/dates';
import { readMyCropsCopy, writeMyCropsCopy, type MyCropEntry, type MyCropsCopy } from '@/lib/myCropsCopy';
import { supabase } from '@/lib/supabase';

import { useSession } from './session';

/** What happened, for the screen to show. `message` is from the backend's rules (CLAUDE.md wording). */
export type MyCropResult =
  | { ok: true; alreadyReady?: boolean }
  | { ok: false; code: string; message?: string };

type MyCrops = {
  items: MyCropEntry[];
  loading: boolean;
  offline: boolean;
  lastUpdated: Date | null;
  add: (cropId: number, plantingDate: IsoDate, availableOffline: boolean) => Promise<MyCropResult>;
  editDate: (entryId: number, plantingDate: IsoDate) => Promise<MyCropResult>;
  harvested: (entryId: number) => Promise<MyCropResult>;
  remove: (entryId: number) => Promise<MyCropResult>;
  keepTracking: (entryId: number) => Promise<MyCropResult>;
  refresh: () => Promise<void>;
};

const MyCropsContext = createContext<MyCrops | null>(null);

type Row = Omit<MyCropEntry, 'crop'> & { crops: Crop | null };

function failure(error: unknown): MyCropResult {
  return error instanceof ApiError
    ? { ok: false, code: error.code, message: error.message }
    : { ok: false, code: 'unknown' };
}

export function MyCropsProvider({ children }: { children: ReactNode }) {
  const { userId } = useSession();
  const [latest, setLatest] = useState<MyCropsCopy | null>(null);
  const [offline, setOffline] = useState(false);

  const copy = useMemo(
    () => (!userId ? null : latest?.userId === userId ? latest : readMyCropsCopy(userId)),
    [userId, latest],
  );
  const items = useMemo(() => copy?.items ?? [], [copy]);

  const refresh = useCallback((): Promise<void> => {
    if (!userId) return Promise.resolve();
    return Promise.resolve(
      supabase
        .from('my_crops')
        .select(
          'entry_id, crop_id, planting_date, estimated_harvest_date, early_harvest_start, auto_clear_date, status, available_offline, crops(*)',
        )
        .eq('user_id', userId)
        .order('estimated_harvest_date', { ascending: true }),
    ).then(({ data, error }) => {
      if (error) {
        setOffline(true);
      } else {
        const rows = (data as unknown as Row[]).map(({ crops, ...rest }) => ({ ...rest, crop: crops }));
        setLatest(writeMyCropsCopy(userId, rows));
        setOffline(false);
      }
    });
  }, [userId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  /** Run a backend change, then download the list again. */
  async function change(action: () => Promise<{ already_ready?: boolean } | void>): Promise<MyCropResult> {
    try {
      const result = await action();
      await refresh();
      return { ok: true, alreadyReady: result ? result.already_ready : undefined };
    } catch (error) {
      return failure(error);
    }
  }

  return (
    <MyCropsContext.Provider
      value={{
        items,
        loading: !!userId && copy === null && !offline,
        offline,
        lastUpdated: copy ? new Date(copy.lastUpdated) : null,
        add: (cropId, plantingDate, availableOffline) =>
          change(() =>
            apiPost('/my-crops', { crop_id: cropId, planting_date: plantingDate, available_offline: availableOffline }),
          ),
        editDate: (entryId, plantingDate) =>
          change(() => apiPatch(`/my-crops/${entryId}`, { planting_date: plantingDate })),
        harvested: (entryId) => change(() => apiPost(`/my-crops/${entryId}/harvested`)),
        remove: (entryId) => change(() => apiDelete(`/my-crops/${entryId}`)),
        keepTracking: (entryId) => change(() => apiPost(`/my-crops/${entryId}/keep-tracking`)),
        refresh,
      }}>
      {children}
    </MyCropsContext.Provider>
  );
}

export function useMyCrops(): MyCrops {
  const myCrops = useContext(MyCropsContext);
  if (!myCrops) throw new Error('useMyCrops must be used inside <MyCropsProvider>');
  return myCrops;
}
