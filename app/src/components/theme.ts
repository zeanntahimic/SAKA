/**
 * Colors and sizes used by every screen. Change them here, not in each screen.
 * The wireframes are grayscale, so these colors are a placeholder until the team picks the final look
 * (the green comes from the Lab 11 architecture diagram).
 */

export const colors = {
  text: '#1A1A1A',
  textMuted: '#5F6368',
  background: '#FFFFFF',
  surface: '#F4F5F2',
  border: '#1A1A1A',
  borderLight: '#D0D3CC',
  primary: '#3D5A35',
  onPrimary: '#FFFFFF',
  error: '#B3261E',
} as const;

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

export const radius = 12;

/** Smallest height of anything a farmer taps (CLAUDE.md: at least 44 px). */
export const minTouchSize = 52;

/** Font sizes for "Normal" text. "Large" multiplies them (Settings > Text size). */
export const fontSizes = { title: 28, heading: 20, body: 17, small: 14 } as const;

export const textScale = { Normal: 1, Large: 1.25 } as const;
