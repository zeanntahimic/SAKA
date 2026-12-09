/**
 * Gives the app `localStorage` on the phone: the crop library, Saved Crops / My Crops copies, settings
 * and the login session are kept there (expo-sqlite's localStorage).
 *
 * If the Expo Go app on the phone does not have expo-sqlite's native part (error "Cannot find native
 * module 'ExpoSQLite'", seen 9 Dec 2026 with an Expo Go that does not match the project's SDK), the app
 * would crash on start. Instead, a memory-only store is used: the app opens and works, but nothing is
 * kept after the app is closed (no offline library, log in again). Updating Expo Go fixes it.
 *
 * Import this file (not 'expo-sqlite/localStorage/install') wherever localStorage is used.
 */

function memoryStorage(): Storage {
  const items = new Map<string, string>();
  return {
    get length() {
      return items.size;
    },
    clear: () => items.clear(),
    getItem: (key) => items.get(key) ?? null,
    key: (index) => [...items.keys()][index] ?? null,
    removeItem: (key) => {
      items.delete(key);
    },
    setItem: (key, value) => {
      items.set(key, String(value));
    },
  };
}

/** false when the memory-only store is used (nothing is saved on the phone). */
export let storageKeptOnPhone = true;

try {
  // require (not import) so a missing native module can be caught here
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  require('expo-sqlite/localStorage/install');
} catch (error) {
  storageKeptOnPhone = false;
  console.warn(
    'expo-sqlite is not available in this Expo Go, so nothing is saved on the phone. Update Expo Go to fix it.',
    error,
  );
}

if (typeof globalThis.localStorage === 'undefined') {
  storageKeptOnPhone = false;
  (globalThis as { localStorage?: Storage }).localStorage = memoryStorage();
}
