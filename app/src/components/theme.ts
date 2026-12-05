/**
 * Colors and sizes used by every screen. Change them here, not in each screen.
 * The wireframes are grayscale, so the look follows the old high-fidelity Figma draft ("SAKA-Draft"):
 * light sage background, white rounded cards, dark green for the main actions.
 */

export const colors = {
  text: '#1A1A1A',
  textMuted: '#5F6368',
  background: '#F2F4EE',
  surface: '#FFFFFF', // cards
  border: '#1A1A1A',
  borderLight: '#D0D3CC',
  primary: '#2E6B34',
  primarySoft: '#E1EEDC', // light green tags and boxes
  onPrimary: '#FFFFFF',
  tag: '#F0E6D9', // beige tags (days to harvest)
  notice: '#FBF1D9', // offline banner
  error: '#B3261E',
} as const;

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

export const radius = 12;

/** Smallest height of anything a farmer taps (CLAUDE.md: at least 44 px). */
export const minTouchSize = 52;

/** Font sizes for "Normal" text. "Large" multiplies them (Settings > Text size). */
export const fontSizes = { title: 28, heading: 20, body: 17, small: 14 } as const;

export const textScale = { Normal: 1, Large: 1.25 } as const;
