/**
 * The crop list kept on the phone, so search and crop details still work offline
 * (UC2 "The App Updates the Offline Crop Library"; CLAUDE.md "Offline Library").
 *
 * A copy of every visible crop, except the crops the user turned "Available offline" off for in
 * Settings > Offline Library (UC13): a crop that is in Saved Crops or My Crops only with offline access
 * off is not kept on the phone.
 *
 * Delta sync (CLAUDE.md: "syncs only crops added/changed/hidden/deleted since last_updated"):
 *   1. get the id and last_updated of every visible crop (small),
 *   2. drop crops that are no longer in that list (hidden or deleted),
 *   3. download full details only for crops changed since the last sync or missing on the phone
 *      (new crops, and crops whose "Available offline" was turned back on).
 * The "changed since" time is the newest last_updated the server sent (database time, not the phone's
 * clock, so a wrong phone clock cannot make the app miss a change).
 */
import 'expo-sqlite/localStorage/install';

import { useCallback, useEffect, useState } from 'react';

import type { Crop } from './cropSearch';
import { readAnyMyCropsCopy } from './myCropsCopy';
import { readAnySavedCropsCopy } from './savedCropsCopy';
import { supabase } from './supabase';

const STORAGE_KEY = 'saka.cropLibrary';

type SavedLibrary = {
  crops: Crop[];
  lastUpdated: string; // when the phone last synced (shown as "last updated")
  syncedUpTo?: string; // newest crops.last_updated received from the server (missing in older copies)
};

let memory: SavedLibrary | null = null; // shared by every screen while the app is open

function readSaved(): SavedLibrary | null {
  if (memory) return memory;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    memory = raw ? (JSON.parse(raw) as SavedLibrary) : null;
  } catch {
    memory = null;
  }
  return memory;
}

/** Crops the user keeps in Saved Crops or My Crops, but only with "Available offline" off. */
function offlineOffCropIds(): Set<number> {
  const choices = new Map<number, boolean>(); // crop id -> kept offline by at least one entry
  const entries = [...(readAnySavedCropsCopy()?.items ?? []), ...(readAnyMyCropsCopy()?.items ?? [])];
  for (const entry of entries) choices.set(entry.crop_id, (choices.get(entry.crop_id) ?? false) || entry.available_offline);
  return new Set([...choices].filter(([, kept]) => !kept).map(([id]) => id));
}

function save(crops: Crop[], syncedUpTo?: string, lastUpdated = new Date().toISOString()) {
  const leaveOut = offlineOffCropIds();
  memory = { crops: crops.filter((crop) => !leaveOut.has(crop.crop_id)), lastUpdated, syncedUpTo };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(memory));
}

/** Logging out clears the crop library from the phone (CLAUDE.md section 5, Settings > Account). */
export function clearCropLibrary() {
  memory = null;
  localStorage.removeItem(STORAGE_KEY);
}

/** After an "Available offline" change: drop the crops that are now off from the phone copy right away.
 * (Crops turned back on come back with the next download.) */
export function applyOfflineChoices() {
  const current = readSaved();
  if (current) save(current.crops, current.syncedUpTo, current.lastUpdated);
}

/** One crop from the copy on the phone (used by the crop details screen). */
export function savedCrop(cropId: number): Crop | null {
  return readSaved()?.crops.find((crop) => crop.crop_id === cropId) ?? null;
}

/** Brings the phone copy up to date, downloading only what changed. Returns the new crop list. */
async function sync(current: SavedLibrary | null): Promise<{ crops: Crop[]; syncedUpTo?: string }> {
  // 1. Which crops are visible now, and when each last changed.
  const { data: stamps, error } = await supabase.from('crops').select('crop_id, last_updated').eq('is_hidden', false);
  if (error) throw error;
  const visible = (stamps ?? []) as { crop_id: number; last_updated: string }[];

  // 2. Keep only crops that are still visible (hidden or deleted ones are dropped).
  const visibleIds = new Set(visible.map((row) => row.crop_id));
  const kept = (current?.crops ?? []).filter((crop) => visibleIds.has(crop.crop_id));

  // 3. Download crops that changed since the last sync or are missing on the phone.
  // Compared as times (not text), since the server may send the same time in another format.
  const since = current?.syncedUpTo ? Date.parse(current.syncedUpTo) : null;
  const keptIds = new Set(kept.map((crop) => crop.crop_id));
  const leaveOut = offlineOffCropIds();
  const needed = visible
    .filter((row) => !leaveOut.has(row.crop_id))
    .filter((row) => !keptIds.has(row.crop_id) || since === null || Date.parse(row.last_updated) > since)
    .map((row) => row.crop_id);

  let fresh: Crop[] = [];
  if (needed.length > 0) {
    const { data, error: detailsError } = await supabase.from('crops').select('*').in('crop_id', needed);
    if (detailsError) throw detailsError;
    fresh = ((data ?? []) as Crop[]).filter((crop) => !crop.is_hidden); // hidden in between the two calls
  }

  const freshById = new Map(fresh.map((crop) => [crop.crop_id, crop]));
  const crops = [...kept.filter((crop) => !freshById.has(crop.crop_id)), ...fresh];
  const newest = visible.reduce<string | undefined>(
    (max, row) => (max === undefined || Date.parse(row.last_updated) > Date.parse(max) ? row.last_updated : max),
    undefined,
  );
  return { crops, syncedUpTo: newest };
}

export type CropLibrary = {
  crops: Crop[];
  loading: boolean; // true only while there is nothing to show yet
  offline: boolean; // the last download failed, so the copy on the phone is shown
  lastUpdated: Date | null;
  refresh: () => Promise<void>;
};

export function useCropLibrary(): CropLibrary {
  const [saved, setSaved] = useState<SavedLibrary | null>(() => readSaved());
  const [loading, setLoading] = useState(saved === null);
  const [offline, setOffline] = useState(false);

  // Sync the crop list; on failure keep showing the copy on the phone.
  const update = useCallback(
    () =>
      sync(readSaved())
        .then(({ crops, syncedUpTo }) => {
          save(crops, syncedUpTo);
          setSaved(memory);
          setOffline(false);
        })
        .catch(() => setOffline(true))
        .finally(() => setLoading(false)),
    [],
  );

  useEffect(() => {
    update();
  }, [update]);

  return {
    crops: saved?.crops ?? [],
    loading,
    offline,
    lastUpdated: saved ? new Date(saved.lastUpdated) : null,
    refresh: update,
  };
}
