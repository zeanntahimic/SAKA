/**
 * Tells whether the on-screen keyboard is open (Android only).
 * The tab layouts use it to hide the tab bar while typing, so the bar stays
 * at the bottom behind the keyboard instead of floating on top of it.
 * On iOS it always returns false: the tab bar there already stays put.
 */
import { useEffect, useState } from 'react';
import { Keyboard, Platform } from 'react-native';

export function useKeyboardOpen(): boolean {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const shown = Keyboard.addListener('keyboardDidShow', () => setOpen(true));
    const hidden = Keyboard.addListener('keyboardDidHide', () => setOpen(false));
    return () => {
      shown.remove();
      hidden.remove();
    };
  }, []);

  return open;
}
