/**
 * Settings > Account > Change phone number (UC13 "The User Manages Their Account").
 * 1. Type the new number: a code is texted to it (backend POST /settings/phone/send-code).
 * 2. Type the code (same rules as log in: 60 s between codes, 5 wrong tries pause codes for 15 minutes).
 *    Right code: the account and the log in use the new number (POST /settings/phone/verify).
 * SMS alerts move to the new number only if they went to the old account number (CLAUDE.md "SMS").
 * Exceptions (UC13): the new number is invalid or already has an account; the code is wrong or expired.
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { ApiError, apiPost } from '@/lib/api';
import { formatPhone } from '@/lib/phone';
import { supabase } from '@/lib/supabase';
import { useSession } from '@/state/session';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { Card } from '../Card';
import { CodeEntry, codeErrorText } from '../CodeEntry';
import { Screen } from '../Screen';
import { TextField } from '../TextField';

type Sent = { sent_to: string };
type Changed = { phone_number: string; sms_moved: boolean };

export function ChangePhoneSettings() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [current, setCurrent] = useState<string | null>(null);
  const [digits, setDigits] = useState('');
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [lockedUntil, setLockedUntil] = useState<Date | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useFocusEffect(
    useCallback(() => {
      if (!userId) return;
      supabase
        .from('users')
        .select('phone_number')
        .eq('user_id', userId)
        .maybeSingle()
        .then(({ data }) => setCurrent(data?.phone_number ?? null));
    }, [userId]),
  );

  async function sendCode(phone: string) {
    await apiPost<Sent>('/settings/phone/send-code', { phone_number: phone });
  }

  async function start() {
    setError(null);
    if (!/^9\d{9}$/.test(digits)) return setError(t('errors.invalid_phone'));
    const phone = `+63${digits}`;
    setBusy(true);
    try {
      await sendCode(phone);
      setLockedUntil(null);
      setSentTo(phone);
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === 'locked') {
        setLockedUntil(new Date(String(problem.details.locked_until)));
        setSentTo(phone);
      } else {
        setError(codeErrorText(problem, t));
      }
    } finally {
      setBusy(false);
    }
  }

  async function verify(code: string) {
    const changed = await apiPost<Changed>('/settings/phone/verify', { phone_number: sentTo, code });
    await supabase.auth.refreshSession(); // the saved log in now carries the new number
    Alert.alert(
      t('settings.changeNumber'),
      [t('settings.phone.changed', { phone: formatPhone(changed.phone_number) }), changed.sms_moved ? t('settings.phone.smsMoved') : '']
        .filter(Boolean)
        .join(' '),
    );
    router.back();
  }

  return (
    <Screen>
      <BackHeader title={t('settings.changeNumber')} />
      {current ? <AppText muted>{t('settings.phone.current', { phone: formatPhone(current) })}</AppText> : null}
      {sentTo ? (
        <CodeEntry
          phone={sentTo}
          lockedUntil={lockedUntil}
          onVerify={verify}
          onResend={() => sendCode(sentTo)}
          onChangeNumber={() => setSentTo(null)}
        />
      ) : (
        <Card>
          <TextField
            label={t('settings.phone.newNumber')}
            prefix="+63"
            placeholder={t('auth.phonePlaceholderAfter63')}
            keyboardType="number-pad"
            textContentType="telephoneNumber"
            autoComplete="tel"
            maxLength={10}
            value={digits}
            onChangeText={(text) => setDigits(text.replace(/\D/g, '').replace(/^0/, ''))}
            error={error}
          />
          <AppText variant="small" muted>
            {t('settings.phone.hint')}
          </AppText>
          <BigButton label={busy ? t('auth.pleaseWait') : t('auth.sendCode')} onPress={start} disabled={busy} />
        </Card>
      )}
    </Screen>
  );
}
