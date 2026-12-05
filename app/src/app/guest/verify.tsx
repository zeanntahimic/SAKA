/**
 * Verify your number (wireframe wf_15) and Too many wrong codes (wireframe wf_16), UC1.
 *
 * The farmer types the 6-digit SMS code. Right code: the backend returns a login session, we save it,
 * and the app opens the farmer's screens by itself (see src/app/_layout.tsx and src/app/index.tsx).
 * Rules (CLAUDE.md section 5): new code after 60 seconds; 5 wrong codes lock for 15 minutes.
 */
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { Card } from '@/components/Card';
import { OtpBoxes } from '@/components/OtpBoxes';
import { FieldLabel } from '@/components/TextField';
import { colors, radius, spacing } from '@/components/theme';
import { ApiError, apiPost } from '@/lib/api';
import { formatPhone } from '@/lib/phone';
import { supabase } from '@/lib/supabase';
import { formatSeconds, useCountdown } from '@/lib/useCountdown';

const RESEND_WAIT_SECONDS = 60;

function secondsFromNow(seconds: number) {
  return new Date(Date.now() + seconds * 1000);
}

type Tokens = { access_token: string; refresh_token: string };

export default function VerifyScreen() {
  const { t } = useTranslation();
  const params = useLocalSearchParams<{ phone: string; purpose: 'login' | 'signup'; lockedUntil?: string }>();
  const phone = params.phone;
  const purpose = params.purpose === 'signup' ? 'signup' : 'login';

  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resendAt, setResendAt] = useState<Date>(() => secondsFromNow(RESEND_WAIT_SECONDS));
  const [lockedUntil, setLockedUntil] = useState<Date | null>(() =>
    params.lockedUntil ? new Date(params.lockedUntil) : null,
  );

  const resendSecondsLeft = useCountdown(resendAt);
  const lockSecondsLeft = useCountdown(lockedUntil);
  const isLocked = lockedUntil !== null && lockSecondsLeft > 0;

  function handleError(err: unknown) {
    if (!(err instanceof ApiError)) return setError(t('errors.unknown'));
    if (err.code === 'locked') {
      setLockedUntil(new Date(String(err.details.locked_until)));
      setError(null);
      setCode('');
      return;
    }
    setError(
      t(`errors.${err.code}`, { defaultValue: t('errors.unknown'), triesLeft: err.details.tries_left ?? '' }),
    );
  }

  async function verify() {
    setError(null);
    if (!/^\d{6}$/.test(code)) return setError(t('auth.enterCodeTitle'));
    setBusy(true);
    try {
      const tokens = await apiPost<Tokens>('/auth/verify-otp', { phone_number: phone, code });
      // Saving the session logs the farmer in; the role guard then opens their screens.
      await supabase.auth.setSession(tokens);
    } catch (err) {
      handleError(err);
      setCode('');
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setError(null);
    setBusy(true);
    try {
      await apiPost('/auth/request-otp', { phone_number: phone, purpose });
      setResendAt(secondsFromNow(RESEND_WAIT_SECONDS));
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  if (isLocked && lockedUntil) {
    // Wireframe wf_16: code entry is paused, with a countdown.
    const unlockTime = lockedUntil.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    return (
      <Screen title={t('auth.lockedTitle')}>
        <AppText>{t('auth.lockedBody')}</AppText>
        <Card style={{ alignItems: 'center', gap: spacing.xs }}>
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
        <BigButton variant="secondary" label={t('auth.changeNumber')} onPress={() => router.back()} />
      </Screen>
    );
  }

  return (
    <Screen title={t('auth.verifyTitle')}>
      <AppText>{t('auth.sentTo', { phone: formatPhone(phone) })}</AppText>

      <Card>
        <View style={{ gap: spacing.xs + 2 }}>
          <FieldLabel text={t('auth.enterCodeTitle')} />
          <OtpBoxes
            value={code}
            onChange={setCode}
            accessibilityLabel={t('auth.codeLabel')}
            hasError={error !== null}
          />
        </View>
        {error ? <ErrorText text={error} /> : null}

        <BigButton label={busy ? t('auth.pleaseWait') : t('auth.verify')} onPress={verify} disabled={busy} />

        {resendSecondsLeft > 0 ? (
          <AppText style={styles.resendWait}>
            {t('auth.resendInTime', { time: formatSeconds(resendSecondsLeft) })}
          </AppText>
        ) : (
          <BigButton variant="secondary" label={t('auth.resend')} onPress={resend} disabled={busy} />
        )}
      </Card>

      <View style={styles.box}>
        <AppText style={{ fontWeight: '700' }}>{t('auth.didntGetIt')}</AppText>
        <AppText variant="small" muted>
          {t('auth.didntGetItBody')}
        </AppText>
      </View>

      <BigButton variant="link" label={t('auth.changeNumber')} onPress={() => router.back()} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  box: {
    gap: spacing.xs,
    padding: spacing.md,
    borderRadius: radius,
    backgroundColor: colors.primarySoft,
  },
  resendWait: { textAlign: 'center', fontWeight: '600', color: colors.primary },
});
