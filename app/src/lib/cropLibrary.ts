/**
 * The crop list kept on the phone, so search and crop details still work offline
 * (UC2 "The App Updates the Offline Crop Library"; CLAUDE.md "Offline Library").
 *
 * A copy of every visible crop, refreshed whenever the app is online, except the crops the user turned
 * "Available offline" off for in Settings > Offline Library (UC13): a crop that is in Saved Crops or
 * My Crops only with offline access off is not kept on the phone.
 * TODO: sync only crops changed since last_updated (delta sync).
 */
import 'expo-sqlite/localStorage/install';

import { useCallback, useEffect, useState } from 'react';

import type { Crop } from './cropSearch';
import { readAnyMyCropsCopy } from './myCropsCopy';
import { readAnySavedCropsCopy } from './savedCropsCopy';
import { supabase } from './supabase';

const STORAGE_KEY = 'saka.cropLibrary';

type SavedLibrary = { crops: Crop[]; lastUpdated: string };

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

function save(crops: Crop[]) {
  const leaveOut = offlineOffCropIds();
  memory = { crops: crops.filter((crop) => !leaveOut.has(crop.crop_id)), lastUpdated: new Date().toISOString() };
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
  if (current) save(current.crops);
}

/** One crop from the copy on the phone (used by the crop details screen). */
export function savedCrop(cropId: number): Crop | null {
  return readSaved()?.crops.find((crop) => crop.crop_id === cropId) ?? null;
}

async function download(): Promise<Crop[]> {
  const { data, error } = await supabase.from('crops').select('*').eq('is_hidden', false);
  if (error) throw error;
  return (data ?? []) as Crop[];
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

  // Download the crop list; on failure keep showing the copy on the phone.
  const update = useCallback(
    () =>
      download()
        .then((crops) => {
          save(crops);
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
