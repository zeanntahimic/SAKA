/**
 * The Saved Crops list kept on the phone, so it can be shown offline (UC3).
 * Logging out removes it (CLAUDE.md section 5, Settings > Account).
 */
import 'expo-sqlite/localStorage/install';

import type { Crop } from './cropSearch';

const STORAGE_KEY = 'saka.savedCrops';

/** One row of saved_crops (D6), with the crop's details. `crop` is null if the crop was deleted. */
export type SavedCrop = {
  saved_id: number;
  crop_id: number;
  saved_at: string;
  available_offline: boolean;
  crop: Crop | null;
};

export type SavedCropsCopy = { userId: string; items: SavedCrop[]; lastUpdated: string };

export function readSavedCropsCopy(userId: string): SavedCropsCopy | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const copy = raw ? (JSON.parse(raw) as SavedCropsCopy) : null;
    return copy && copy.userId === userId ? copy : null; // never show another account's list
  } catch {
    return null;
  }
}

export function writeSavedCropsCopy(userId: string, items: SavedCrop[]): SavedCropsCopy {
  const copy = { userId, items, lastUpdated: new Date().toISOString() };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(copy));
  return copy;
}

export function clearSavedCropsCopy() {
  localStorage.removeItem(STORAGE_KEY);
}

/** The copy on the phone, whoever it belongs to (it is always the logged-in user's; cleared on log out). */
export function readAnySavedCropsCopy(): SavedCropsCopy | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as SavedCropsCopy) : null;
  } catch {
    return null;
  }
}
