/**
 * Colors and sizes used by every screen. Change them here, not in each screen.
 * Values come from the high-fidelity Figma draft ("SAKA-Draft", frame "01 Welcome – Log In / Sign Up").
 * Text sizes stay larger than the draft for farmers (CLAUDE.md: large buttons, clear labels).
 */

export const colors = {
  text: '#16301E',
  textMuted: '#5D6E61',
  label: '#3C5442', // field labels ("Mobile number")
  placeholder: '#7C8C7F',
  background: '#F3F7EF',
  surface: '#FFFFFF', // cards
  inputBackground: '#FAFCF8',
  border: '#D5E2CF',
  borderLight: '#D5E2CF',
  primary: '#2F7D3E',
  primaryDark: '#1E5B2E',
  primarySoft: '#EEF4EA', // light green boxes, Log In / Sign Up switch
  codeBox: '#F2F9EE', // filled code boxes
  codeBoxBorder: '#9CCB8A',
  onPrimary: '#FFFFFF',
  onPrimaryFaint: 'rgba(255,255,255,0.4)', // chip borders on the green header
  tag: '#F0E6D9', // beige tags (days to harvest)
  notice: '#FBF1D9', // offline banner, auto-clear notice
  warning: '#D9922B', // early-harvest window bar
  warningSoft: '#FBE7C8',
  dangerSoft: '#F9DEDC', // auto-clear warning tag
  error: '#B3261E',
} as const;

/** The green header behind the log in card. */
export const headerGradient = `linear-gradient(180deg, ${colors.primaryDark} 0%, ${colors.primary} 100%)`;

/** The soft shadow under white cards. */
export const cardShadow = '0px 1px 3px rgba(22, 48, 30, 0.08)';

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

/** Corner rounding. `radius` is the everyday value; the others match the draft's cards and buttons. */
export const radius = 13;
export const radii = { input: 13, button: 15, card: 18, chip: 999, checkbox: 6 } as const;

/** Smallest height of anything a farmer taps (CLAUDE.md: at least 44 px). */
export const minTouchSize = 52;

/** Font sizes for "Normal" text. "Large" multiplies them (Settings > Text size). */
export const fontSizes = { title: 28, heading: 20, body: 17, small: 14 } as const;

export const textScale = { Normal: 1, Large: 1.25 } as const;
