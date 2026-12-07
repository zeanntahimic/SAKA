/**
 * The My Crops list kept on the phone, so planted crops and their dates show offline (UC4).
 * Logging out removes it (CLAUDE.md section 5, Settings > Account).
 */
import 'expo-sqlite/localStorage/install';

import type { Crop } from './cropSearch';
import type { MyCropDates } from './myCropStage';

const STORAGE_KEY = 'saka.myCrops';

/** One row of my_crops (D7), with the crop's details. */
export type MyCropEntry = MyCropDates & {
  entry_id: number;
  crop_id: number;
  status: string;
  available_offline: boolean;
  crop: Crop | null;
};

export type MyCropsCopy = { userId: string; items: MyCropEntry[]; lastUpdated: string };

export function readMyCropsCopy(userId: string): MyCropsCopy | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const copy = raw ? (JSON.parse(raw) as MyCropsCopy) : null;
    return copy && copy.userId === userId ? copy : null; // never show another account's list
  } catch {
    return null;
  }
}

export function writeMyCropsCopy(userId: string, items: MyCropEntry[]): MyCropsCopy {
  const copy = { userId, items, lastUpdated: new Date().toISOString() };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(copy));
  return copy;
}

export function clearMyCropsCopy() {
  localStorage.removeItem(STORAGE_KEY);
}

/** The copy on the phone, whoever it belongs to (it is always the logged-in user's; cleared on log out). */
export function readAnyMyCropsCopy(): MyCropsCopy | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as MyCropsCopy) : null;
  } catch {
    return null;
  }
}
