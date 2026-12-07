/**
 * How much SAKA keeps on this phone and how much space is free (Settings > Offline Library, UC13).
 * "Used" adds up everything SAKA saved (crop library, Saved Crops, My Crops, seasons, settings).
 * Free space comes from expo-file-system.
 */
import 'expo-sqlite/localStorage/install';

import { Paths } from 'expo-file-system';

const KEY_PREFIX = 'saka.';

/** Bytes a text takes when saved (UTF-8). */
export function textBytes(text: string): number {
  return new TextEncoder().encode(text).length;
}

export function sakaBytesUsed(): number {
  let total = 0;
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key?.startsWith(KEY_PREFIX)) total += textBytes(key) + textBytes(localStorage.getItem(key) ?? '');
  }
  return total;
}

/** Free space on the phone in bytes, or null if the phone does not tell. */
export function freeBytes(): number | null {
  try {
    return Paths.availableDiskSpace;
  } catch {
    return null;
  }
}

/** 1536 -> "1.5 KB", 3_500_000 -> "3.3 MB", 64_000_000_000 -> "59.6 GB". */
export function formatBytes(bytes: number): string {
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${unit === 0 ? value : value.toFixed(1)} ${units[unit]}`;
}
