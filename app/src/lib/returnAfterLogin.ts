/**
 * "After signing in, a user who tapped Save returns to that crop" (CLAUDE.md section 4).
 * The guest's crop is remembered here and opened once, right after log in or sign up.
 */
import 'expo-sqlite/localStorage/install';

const STORAGE_KEY = 'saka.returnToCrop';

export function rememberCropForAfterLogin(cropId: number) {
  localStorage.setItem(STORAGE_KEY, String(cropId));
}

/** The remembered crop (then forgotten), or null. */
export function takeCropForAfterLogin(): number | null {
  const value = localStorage.getItem(STORAGE_KEY);
  localStorage.removeItem(STORAGE_KEY);
  const cropId = Number(value);
  return value && Number.isInteger(cropId) ? cropId : null;
}
