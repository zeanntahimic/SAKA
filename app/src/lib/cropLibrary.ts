/**
 * The crop list kept on the phone, so search and crop details still work offline
 * (UC2 "The App Updates the Offline Crop Library"; CLAUDE.md "Offline Library").
 *
 * For now this is a simple copy of every visible crop, refreshed whenever the app is online.
 * TODO (Offline Library, UC13): sync only crops changed since last_updated, per-crop
 * "Available offline" toggles and storage sizes, using expo-sqlite tables.
 */
import 'expo-sqlite/localStorage/install';

import { useCallback, useEffect, useState } from 'react';

import type { Crop } from './cropSearch';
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

function save(crops: Crop[]) {
  memory = { crops, lastUpdated: new Date().toISOString() };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(memory));
}

/** Logging out clears the crop library from the phone (CLAUDE.md section 5, Settings > Account). */
export function clearCropLibrary() {
  memory = null;
  localStorage.removeItem(STORAGE_KEY);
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
