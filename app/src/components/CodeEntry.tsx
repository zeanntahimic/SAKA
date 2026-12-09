/**
 * Typing a 6-digit code that was texted to a number, outside log in: a new account number
 * (Settings > Account, UC13) and another number for SMS alerts (UC10).
 * Same rules and look as the log in code screen (wf_15, wf_16): new code after 60 seconds,
 * 5 wrong codes pause codes for 15 minutes with a countdown.
 */
import type { TFunction } from 'i18next';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { ApiError } from '@/lib/api';
import { formatPhone } from '@/lib/phone';
import { formatSeconds, useCountdown } from '@/lib/useCountdown';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ErrorText } from './ErrorText';
import { OtpBoxes } from './OtpBoxes';
import { FieldLabel } from './TextField';
import { colors, spacing } from './theme';

export const RESEND_WAIT_SECONDS = 60;

export function secondsFromNow(seconds: number) {
  return new Date(Date.now() + seconds * 1000);
}

/** The text for a backend error code (same keys as log in). */
export function codeErrorText(problem: unknown, t: TFunction): string {
  if (!(problem instanceof ApiError)) return t('errors.unknown');
  if (problem.code === 'network') return t('common.needsInternet');
  return t(`errors.${problem.code}`, { defaultValue: t('errors.unknown'), triesLeft: problem.details.tries_left ?? '' });
}

type Props = {
  phone: string;
  /** Check the code; throw the ApiError to show it. */
  onVerify: (code: string) => Promise<void>;
  onResend: () => Promise<void>;
  /** "Change number": back to typing the number. */
  onChangeNumber: () => void;
  lockedUntil?: Date | null;
};

export function CodeEntry({ phone, onVerify, onResend, onChangeNumber, lockedUntil: startLocked = null }: Props) {
  const { t } = useTranslation();
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resendAt, setResendAt] = useState<Date>(() => secondsFromNow(RESEND_WAIT_SECONDS));
  const [lockedUntil, setLockedUntil] = useState<Date | null>(startLocked);
  const resendSecondsLeft = useCountdown(resendAt);
  const lockSecondsLeft = useCountdown(lockedUntil);

  function handle(problem: unknown) {
    if (problem instanceof ApiError && problem.code === 'locked') {
      setLockedUntil(new Date(String(problem.details.locked_until)));
      setError(null);
      return;
    }
    setError(codeErrorText(problem, t));
  }

  async function verify() {
    setError(null);
    if (!/^\d{6}$/.test(code)) return setError(t('auth.enterCodeTitle'));
    setBusy(true);
    try {
      await onVerify(code);
    } catch (problem) {
      handle(problem);
      setCode('');
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setError(null);
    setBusy(true);
    try {
      await onResend();
      setResendAt(secondsFromNow(RESEND_WAIT_SECONDS));
    } catch (problem) {
      handle(problem);
    } finally {
      setBusy(false);
    }
  }

  if (lockedUntil && lockSecondsLeft > 0) {
    const unlockTime = lockedUntil.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    return (
      <Card style={{ alignItems: 'center', gap: spacing.xs }}>
        <AppText style={{ fontWeight: '700' }}>{t('auth.lockedTitle')}</AppText>
        <AppText style={{ textAlign: 'center' }}>{t('auth.lockedBody')}</AppText>
        <View accessible accessibilityLabel={`${t('auth.tryAgainIn')} ${formatSeconds(lockSecondsLeft)}`} style={{ alignItems: 'center' }}>
          <AppText variant="small" muted>
            {t('auth.tryAgainIn')}
          </AppText>
          <AppText variant="title" style={{ color: colors.primaryDark, fontSize: 40, lineHeight: 48 }}>
            {formatSeconds(lockSecondsLeft)}
          </AppText>
        </View>
        <AppText variant="small" muted>
          {t('auth.unlocksAt', { time: unlockTime })}
        </AppText>
      </Card>
    );
  }

  return (
    <Card>
      <AppText>{t('auth.sentTo', { phone: formatPhone(phone) })}</AppText>
      <View style={{ gap: spacing.xs + 2 }}>
        <FieldLabel text={t('auth.enterCodeTitle')} />
        <OtpBoxes value={code} onChange={setCode} accessibilityLabel={t('auth.codeLabel')} hasError={error !== null} />
      </View>
      {error ? <ErrorText text={error} /> : null}
      <BigButton label={busy ? t('auth.pleaseWait') : t('auth.verify')} onPress={verify} disabled={busy} />
      {resendSecondsLeft > 0 ? (
        <AppText style={{ textAlign: 'center', fontWeight: '600', color: colors.primary }}>
          {t('auth.resendInTime', { time: formatSeconds(resendSecondsLeft) })}
        </AppText>
      ) : (
        <BigButton variant="secondary" label={t('auth.resend')} onPress={resend} disabled={busy} />
      )}
      <BigButton variant="link" label={t('auth.changeNumber')} onPress={onChangeNumber} disabled={busy} />
    </Card>
  );
}
