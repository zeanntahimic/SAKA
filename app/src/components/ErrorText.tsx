/** A red message under a field, read out by screen readers when it appears. */
import { AppText } from './AppText';
import { colors } from './theme';

export function ErrorText({ text }: { text: string }) {
  return (
    <AppText variant="small" accessibilityLiveRegion="polite" style={{ color: colors.error }}>
      {text}
    </AppText>
  );
}
