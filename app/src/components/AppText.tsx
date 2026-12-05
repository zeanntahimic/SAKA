/** Text that follows the user's Text size setting (Normal or Large). Use it instead of <Text>. */
import { Text, type TextProps } from 'react-native';

import { useSettings } from '@/state/settings';

import { colors, fontSizes, textScale } from './theme';

type Props = TextProps & {
  variant?: keyof typeof fontSizes;
  muted?: boolean;
};

export function AppText({ variant = 'body', muted = false, style, ...rest }: Props) {
  const { textSize } = useSettings();
  const size = fontSizes[variant] * textScale[textSize];
  return (
    <Text
      style={[
        {
          fontSize: size,
          lineHeight: Math.round(size * 1.35),
          color: muted ? colors.textMuted : colors.text,
          fontWeight: variant === 'title' || variant === 'heading' ? '700' : '400',
        },
        style,
      ]}
      {...rest}
    />
  );
}
