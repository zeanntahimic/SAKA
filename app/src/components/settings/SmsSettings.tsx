/**
 * Settings > SMS Alerts (UC10, team decision 8 Dec 2026: the simple version).
 * Free texts to the account's own number, all three types (weather alerts, planting season updates,
 * harvest reminders), in the app's language. Subscribe, or unsubscribe (asks first; push stays on).
 * Not yet: another number with a code, choosing types, the STOP reply.
 * Backend: GET /sms/subscription, POST /sms/subscribe, POST /sms/unsubscribe.
 */
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { ApiError, apiGet, apiPost } from '@/lib/api';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { Card } from '../Card';
import { ErrorText } from '../ErrorText';
import { Screen } from '../Screen';

export type SmsSubscription = { subscribed: boolean; phone_number: string | null };

export function SmsSettings() {
  const { t } = useTranslation();
  const [subscription, setSubscription] = useState<SmsSubscription | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const showError = useCallback(
    (problem: unknown) => {
      const code = problem instanceof ApiError ? problem.code : 'unknown';
      setError(t(code === 'network' ? 'common.needsInternet' : `errors.${code}`, { defaultValue: t('common.errorGeneric') }));
    },
    [t],
  );

  useFocusEffect(
    useCallback(() => {
      apiGet<SmsSubscription>('/sms/subscription').then(setSubscription, showError);
    }, [showError]),
  );

  async function subscribe() {
    setBusy(true);
    setError(null);
    try {
      setSubscription(await apiPost<SmsSubscription>('/sms/subscribe'));
      Alert.alert(t('settings.smsAlerts'), t('settings.sms.subscribed'));
    } catch (problem) {
      showError(problem);
    } finally {
      setBusy(false);
    }
  }

  function confirmUnsubscribe() {
    Alert.alert(t('settings.smsAlerts'), t('settings.sms.unsubscribeConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('settings.sms.unsubscribe'),
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          setError(null);
          try {
            await apiPost('/sms/unsubscribe');
            setSubscription((current) => ({ phone_number: current?.phone_number ?? null, subscribed: false }));
            Alert.alert(t('settings.smsAlerts'), t('settings.sms.unsubscribed'));
          } catch (problem) {
            showError(problem);
          } finally {
            setBusy(false);
          }
        },
      },
    ]);
  }

  const phone = subscription?.phone_number ?? '';
  return (
    <Screen>
      <BackHeader title={t('settings.smsAlerts')} />
      {subscription === null && !error ? <AppText muted>{t('common.loading')}</AppText> : null}
      {subscription ? (
        <Card>
          <AppText style={{ fontWeight: '700' }}>
            {subscription.subscribed ? t('settings.sms.onBody', { phone }) : t('settings.sms.offBody')}
          </AppText>
          <AppText muted>{t('signup.smsOptInNote')}</AppText>
          <AppText variant="small" muted>
            {t('settings.sms.free')}
          </AppText>
          {subscription.subscribed ? (
            <BigButton label={t('settings.sms.unsubscribe')} variant="secondary" onPress={confirmUnsubscribe} disabled={busy} />
          ) : (
            <BigButton label={t('settings.sms.subscribe')} onPress={subscribe} disabled={busy} />
          )}
        </Card>
      ) : null}
      {error ? <ErrorText text={error} /> : null}
    </Screen>
  );
}
