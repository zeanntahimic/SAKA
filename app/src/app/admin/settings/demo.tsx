/**
 * Settings > Demo mode (admins only, showcase). Exists only when the backend runs with DEMO_MODE=true:
 * otherwise the backend answers 404 and the Settings row is not shown.
 *  - Simulate weather: pick a location and a scenario; the backend runs the real storm rules on it
 *    and sends the storm alert / advisory / all-clear (push + SMS) to test users.
 *  - Send seasonal notification now: the planting season alert for a chosen month.
 *  - Reset demo: back to the real Open-Meteo forecasts.
 * Demo alerts start with "[DEMO]" and reach only test users (sms_subscriptions.is_test).
 * Backend: GET /demo/status, POST /demo/weather, POST /demo/season, POST /demo/reset.
 */
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { SelectField } from '@/components/SelectField';
import { SectionLabel } from '@/components/SettingsRows';
import { spacing } from '@/components/theme';
import { apiGet, apiPost } from '@/lib/api';

type Scenario = 'typhoon' | 'heavy_rain' | 'clear';
type DemoStatus = {
  locations: { psgc_code: string; name: string; test_users: number }[];
  simulations: { psgc_code: string; scenario: Scenario; level: string }[];
  test_users: number;
};

export default function DemoScreen() {
  const { t } = useTranslation();
  const [status, setStatus] = useState<DemoStatus | null>(null);
  const [psgcCode, setPsgcCode] = useState<string | null>(null);
  const [scenario, setScenario] = useState<Scenario>('typhoon');
  const [month, setMonth] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    apiGet<DemoStatus>('/demo/status').then(setStatus, () => setError(t('common.needsInternet')));
  }, [t]);
  useFocusEffect(load);

  async function run(path: string, body?: unknown) {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const answer = await apiPost<{ explanation: string }>(path, body);
      setResult(answer.explanation);
      load();
    } catch {
      setError(t('common.errorGeneric'));
    } finally {
      setBusy(false);
    }
  }

  function confirmReset() {
    Alert.alert(t('demo.reset'), t('demo.resetConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('demo.reset'), style: 'destructive', onPress: () => void run('/demo/reset') },
    ]);
  }

  const months = t('months', { returnObjects: true }) as string[];
  const placeOf = (code: string) => status?.locations.find((row) => row.psgc_code === code)?.name ?? code;

  return (
    <Screen>
      <BackHeader title={t('demo.title')} />
      <AppText muted>{t('demo.note')}</AppText>
      {status ? (
        <AppText variant="small" style={{ fontWeight: '700' }}>
          {t('demo.testUsers', { count: status.test_users })}
        </AppText>
      ) : null}

      <SectionLabel text={t('demo.weatherTitle')} />
      <Card>
        <SelectField
          label={t('demo.location')}
          placeholder={t('demo.location')}
          cancelLabel={t('common.cancel')}
          options={(status?.locations ?? []).map((row) => ({
            value: row.psgc_code,
            label: `${row.name} (${t('demo.testUsers', { count: row.test_users })})`,
          }))}
          selected={psgcCode}
          onChange={setPsgcCode}
        />
        <ChoiceChips
          accessibilityLabel={t('demo.scenario')}
          options={(['typhoon', 'heavy_rain', 'clear'] as const).map((value) => ({ value, label: t(`demo.scenarios.${value}`) }))}
          selected={scenario}
          onChange={setScenario}
        />
        <BigButton
          label={t('demo.simulate')}
          disabled={busy || !psgcCode}
          onPress={() => void run('/demo/weather', { psgc_code: psgcCode, scenario })}
        />
        {status?.simulations.length ? (
          <View style={{ gap: spacing.xs }}>
            {status.simulations.map((row) => (
              <AppText key={row.psgc_code} variant="small" muted>
                {t('demo.simulating', { place: placeOf(row.psgc_code), scenario: t(`demo.scenarios.${row.scenario}`), level: row.level })}
              </AppText>
            ))}
          </View>
        ) : null}
      </Card>

      <SectionLabel text={t('demo.seasonTitle')} />
      <Card>
        <SelectField
          label={t('demo.month')}
          placeholder={t('demo.month')}
          cancelLabel={t('common.cancel')}
          options={months.map((name, index) => ({ value: String(index + 1), label: name }))}
          selected={month}
          onChange={setMonth}
        />
        <BigButton label={t('demo.sendSeason')} disabled={busy || !month} onPress={() => void run('/demo/season', { month: Number(month) })} />
      </Card>

      {result ? (
        <Card>
          <AppText>{result}</AppText>
        </Card>
      ) : null}
      {error ? <ErrorText text={error} /> : null}

      <BigButton label={t('demo.reset')} variant="secondary" disabled={busy} onPress={confirmReset} />
    </Screen>
  );
}
