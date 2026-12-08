/**
 * Settings > Test SMS (admins only): sends one text through the SMS gateway (SMSGate) and shows its
 * state as it changes (pending -> sent -> delivered, or failed), plus the gateway's status.
 * Backend: POST /admin/sms/test, GET /admin/sms/status/{sms_id}, GET /admin/sms/health,
 * GET /admin/sms/recipients (accounts to pick from, numbers partly hidden).
 */
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { TextField } from '@/components/TextField';
import { spacing } from '@/components/theme';
import { ApiError, apiGet, apiPost } from '@/lib/api';

type Health = { mode: string; ok: boolean; detail: string };
type Recipient = { user_id: string; phone_number: string; role: string; name: string | null; is_me: boolean };
type SmsState = { sms_id: number; status: string; mode: string; phone_number: string; error: string | null; message: string };

const FINAL = ['delivered', 'failed', 'mocked'];
const ASK_EVERY_MS = 4000;
const ASK_AT_MOST = 15; // about a minute

export default function SmsTestScreen() {
  const { t } = useTranslation();
  const [health, setHealth] = useState<Health | null>(null);
  const [phone, setPhone] = useState('');
  const [recipients, setRecipients] = useState<Recipient[]>([]);
  const [picked, setPicked] = useState(''); // user_id of a picked account, '' = the number box
  const [sms, setSms] = useState<SmsState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<Health>('/admin/sms/health').then(setHealth, () => setError(t('common.needsInternet')));
    apiGet<Recipient[]>('/admin/sms/recipients').then(setRecipients, () => setRecipients([]));
  }, [t]);

  // Ask the backend for the text's state until it is final (live state on screen).
  useEffect(() => {
    if (!sms || FINAL.includes(sms.status)) return;
    let asked = 0;
    const timer = setInterval(() => {
      asked += 1;
      apiGet<SmsState>(`/admin/sms/status/${sms.sms_id}`).then((now) => {
        setSms(now);
        if (FINAL.includes(now.status) || asked >= ASK_AT_MOST) clearInterval(timer);
      }, () => clearInterval(timer));
    }, ASK_EVERY_MS);
    return () => clearInterval(timer);
  }, [sms?.sms_id, sms?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  async function send() {
    setBusy(true);
    setError(null);
    setSms(null);
    try {
      const to = picked ? { user_id: picked } : phone.trim() ? { phone_number: phone.trim() } : {};
      setSms(await apiPost<SmsState>('/admin/sms/test', to));
    } catch (problem) {
      const code = problem instanceof ApiError ? problem.code : 'unknown';
      setError(code === 'invalid_phone' || code === 'no_account' ? t('settings.sms.invalidNumber') : code === 'network' ? t('common.needsInternet') : t('common.errorGeneric'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <BackHeader title={t('smsTest.title')} />
      <AppText muted>{t('smsTest.hint')}</AppText>
      {health ? (
        <AppText variant="small" style={{ fontWeight: '700' }}>
          {t('smsTest.gateway', { detail: health.detail })}
        </AppText>
      ) : null}
      {recipients.length > 0 ? (
        <View style={{ gap: spacing.xs }}>
          <AppText style={{ fontWeight: '700' }}>{t('smsTest.pickAccount')}</AppText>
          <ChoiceChips
            accessibilityLabel={t('smsTest.pickAccount')}
            selected={picked}
            onChange={setPicked}
            options={[
              { value: '', label: t('smsTest.typeNumber') },
              ...recipients.map((account) => ({
                value: account.user_id,
                label: [
                  account.phone_number,
                  account.name,
                  account.is_me ? t('smsTest.me') : t(`smsTest.role.${account.role}`, { defaultValue: account.role }),
                ]
                  .filter(Boolean)
                  .join(' · '),
              })),
            ]}
          />
        </View>
      ) : null}
      {picked ? null : (
        <TextField label={t('smsTest.phoneLabel')} value={phone} onChangeText={setPhone} keyboardType="phone-pad" placeholder="0917 123 4567" />
      )}
      <BigButton label={t('smsTest.send')} onPress={send} disabled={busy} />
      {error ? <ErrorText text={error} /> : null}
      {sms ? (
        <Card>
          <View style={{ gap: spacing.xs }}>
            <AppText style={{ fontWeight: '700' }}>
              {t('smsTest.state', { status: t(`smsTest.status.${sms.status}`, { defaultValue: sms.status }) })}
            </AppText>
            <AppText variant="small" muted>
              {t('smsTest.sentTo', { phone: sms.phone_number })} · {sms.mode}
            </AppText>
            <AppText variant="small">{sms.message}</AppText>
            {sms.error ? <ErrorText text={sms.error} /> : null}
          </View>
        </Card>
      ) : null}
    </Screen>
  );
}
