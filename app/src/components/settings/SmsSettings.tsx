/**
 * Settings > SMS Alerts (UC10 SMS Alerts Subscription). Free texts; push notifications always stay.
 *  - Choose the types: weather alerts, planting season updates, harvest reminders (all on by default).
 *    Turning off the last one asks to confirm unsubscribing (CLAUDE.md "SMS").
 *  - My number (no code: it was checked at log in) or another number, e.g. a family member's phone:
 *    a code is texted to that number first (same rules as every code, CodeEntry).
 *  - Unsubscribe (asks first). Replying STOP to any SAKA text also stops them (backend webhook).
 * Backend: GET /sms/subscription, POST /sms/subscribe, POST /sms/other-number/send-code and /verify,
 * PATCH /sms/types, POST /sms/unsubscribe.
 */
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { ApiError, apiGet, apiPatch, apiPost } from '@/lib/api';
import { formatPhone } from '@/lib/phone';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { Card } from '../Card';
import { ChoiceChips } from '../ChoiceChips';
import { CodeEntry, codeErrorText } from '../CodeEntry';
import { ErrorText } from '../ErrorText';
import { Screen } from '../Screen';
import { RowGroup, SectionLabel, ToggleRow } from '../SettingsRows';
import { TextField } from '../TextField';

type SmsType = 'weather_alerts' | 'planting_season_updates' | 'harvest_reminders';
type Types = Record<SmsType, boolean>;

export type SmsSubscription = {
  subscribed: boolean;
  phone_number: string | null;
  account_number: string | null;
  types: Types | null;
  waiting_number: string | null;
};

const ALL_ON: Types = { weather_alerts: true, planting_season_updates: true, harvest_reminders: true };
const TYPE_KEYS: Record<SmsType, string> = {
  weather_alerts: 'settings.notif.weatherAlerts',
  planting_season_updates: 'settings.notif.plantingSeason',
  harvest_reminders: 'settings.notif.harvestReminders',
};

export function SmsSettings() {
  const { t } = useTranslation();
  const [subscription, setSubscription] = useState<SmsSubscription | null>(null);
  const [types, setTypes] = useState<Types>(ALL_ON);
  const [whose, setWhose] = useState<'mine' | 'other'>('mine');
  const [digits, setDigits] = useState('');
  const [editing, setEditing] = useState(false); // subscribed, and changing the number
  const [lockedUntil, setLockedUntil] = useState<Date | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const show = useCallback((next: SmsSubscription) => {
    setSubscription(next);
    if (next.types) setTypes(next.types);
  }, []);

  const load = useCallback(() => {
    apiGet<SmsSubscription>('/sms/subscription').then(show, (problem) => setError(codeErrorText(problem, t)));
  }, [show, t]);
  useFocusEffect(load);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === 'locked') {
        setLockedUntil(new Date(String(problem.details.locked_until)));
        load();
      } else {
        setError(codeErrorText(problem, t));
      }
    } finally {
      setBusy(false);
    }
  }

  function start() {
    if (!Object.values(types).some(Boolean)) return setError(t('errors.no_sms_types'));
    if (whose === 'mine') {
      return run(async () => {
        show(await apiPost<SmsSubscription>('/sms/subscribe', { types }));
        setEditing(false);
        Alert.alert(t('settings.smsAlerts'), t('settings.sms.subscribed'));
      });
    }
    if (!/^9\d{9}$/.test(digits)) return setError(t('settings.sms.invalidNumber'));
    return run(async () => {
      await apiPost('/sms/other-number/send-code', { phone_number: `+63${digits}`, types });
      setLockedUntil(null);
      load(); // shows the code entry for the waiting number
    });
  }

  async function verify(code: string) {
    show(await apiPost<SmsSubscription>('/sms/other-number/verify', { code }));
    setEditing(false);
    setDigits('');
    Alert.alert(t('settings.smsAlerts'), t('settings.sms.subscribed'));
  }

  function changeType(type: SmsType, value: boolean) {
    const next = { ...types, [type]: value };
    if (!subscription?.subscribed) return setTypes(next);
    if (!Object.values(next).some(Boolean)) {
      // The last type turned off: ask, then unsubscribe (CLAUDE.md "SMS").
      return Alert.alert(t('settings.smsAlerts'), t('settings.sms.allOffConfirm'), [
        { text: t('common.cancel'), style: 'cancel' },
        { text: t('settings.sms.unsubscribe'), style: 'destructive', onPress: () => void run(async () => show(await apiPatch<SmsSubscription>('/sms/types', next))) },
      ]);
    }
    setTypes(next);
    void run(async () => show(await apiPatch<SmsSubscription>('/sms/types', next)));
  }

  function confirmUnsubscribe() {
    Alert.alert(t('settings.smsAlerts'), t('settings.sms.unsubscribeConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('settings.sms.unsubscribe'),
        style: 'destructive',
        onPress: () =>
          void run(async () => {
            await apiPost('/sms/unsubscribe');
            load();
            Alert.alert(t('settings.smsAlerts'), t('settings.sms.unsubscribed'));
          }),
      },
    ]);
  }

  const own = subscription?.account_number ?? '';
  const waiting = subscription?.waiting_number ?? null;
  const choosing = subscription !== null && (!subscription.subscribed || editing);

  return (
    <Screen>
      <BackHeader title={t('settings.smsAlerts')} />
      {subscription === null && !error ? <AppText muted>{t('common.loading')}</AppText> : null}

      {subscription ? (
        <Card>
          <AppText style={{ fontWeight: '700' }}>
            {subscription.subscribed
              ? t('settings.sms.onBody', { phone: formatPhone(subscription.phone_number ?? '') })
              : t('settings.sms.offBody')}
          </AppText>
          <AppText variant="small" muted>
            {t('settings.sms.free')} {t('settings.sms.stopHint')}
          </AppText>
        </Card>
      ) : null}

      {subscription ? (
        <>
          <SectionLabel text={t('settings.sms.typesTitle')} />
          <RowGroup>
            {(Object.keys(TYPE_KEYS) as SmsType[]).map((type) => (
              <ToggleRow key={type} label={t(TYPE_KEYS[type])} value={types[type]} onChange={(value) => changeType(type, value)} disabled={busy} />
            ))}
          </RowGroup>
        </>
      ) : null}

      {waiting ? (
        <>
          <SectionLabel text={t('settings.sms.checkNumber')} />
          <CodeEntry
            phone={waiting}
            lockedUntil={lockedUntil}
            onVerify={verify}
            onResend={async () => {
              await apiPost('/sms/other-number/send-code', { phone_number: waiting, types });
            }}
            onChangeNumber={() => {
              setWhose('other');
              setDigits(waiting.replace(/^\+63/, ''));
              setEditing(true);
              setSubscription({ ...subscription!, waiting_number: null });
            }}
          />
        </>
      ) : choosing ? (
        <>
          <SectionLabel text={t('settings.sms.sendTo')} />
          <Card>
            <ChoiceChips
              accessibilityLabel={t('settings.sms.sendTo')}
              options={[
                { value: 'mine', label: t('settings.sms.myNumber', { phone: formatPhone(own) }) },
                { value: 'other', label: t('settings.sms.otherNumber') },
              ]}
              selected={whose}
              onChange={setWhose}
            />
            {whose === 'other' ? (
              <>
                <TextField
                  label={t('settings.sms.theirNumber')}
                  prefix="+63"
                  placeholder={t('auth.phonePlaceholderAfter63')}
                  keyboardType="number-pad"
                  textContentType="telephoneNumber"
                  maxLength={10}
                  value={digits}
                  onChangeText={(text) => setDigits(text.replace(/\D/g, '').replace(/^0/, ''))}
                />
                <AppText variant="small" muted>
                  {t('settings.sms.otherHint')}
                </AppText>
              </>
            ) : null}
            <BigButton
              label={busy ? t('auth.pleaseWait') : whose === 'other' ? t('auth.sendCode') : t('settings.sms.subscribe')}
              onPress={start}
              disabled={busy}
            />
            {editing ? <BigButton variant="link" label={t('common.cancel')} onPress={() => setEditing(false)} disabled={busy} /> : null}
          </Card>
        </>
      ) : subscription?.subscribed ? (
        <>
          <BigButton variant="secondary" label={t('settings.sms.changeNumber')} onPress={() => setEditing(true)} disabled={busy} />
          <BigButton variant="secondary" label={t('settings.sms.unsubscribe')} onPress={confirmUnsubscribe} disabled={busy} />
        </>
      ) : null}

      {error ? <ErrorText text={error} /> : null}
    </Screen>
  );
}
