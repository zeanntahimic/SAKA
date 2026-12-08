/**
 * "Planting check" on crop details (UC9, wireframe wf_04). The farmer taps "Check planting"; the backend
 * compares the next 7 days of forecast with the storm thresholds and this crop's ideal values.
 * Guests see what the feature offers plus Sign Up / Log In instead (CLAUDE.md section 4).
 */
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { ApiError } from '@/lib/api';
import type { Crop } from '@/lib/cropSearch';
import { cropName } from '@/lib/cropText';
import { checkPlanting, resultTone, type PlantingCheck } from '@/lib/weatherCheck';
import { useSession } from '@/state/session';
import { useSettings } from '@/state/settings';

import { AccountPromptModal } from './AccountPrompt';
import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ErrorText } from './ErrorText';
import { ForecastNote } from './ForecastNote';
import { Tag } from './Tag';
import { spacing } from './theme';
import { weatherResultKey } from '@/i18n/keys';

export function PlantingCheckCard({ crop }: { crop: Crop }) {
  const { t } = useTranslation();
  const { role } = useSession();
  const { language } = useSettings();
  const [check, setCheck] = useState<PlantingCheck | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [promptOpen, setPromptOpen] = useState(false);

  // Guests see a sign-up prompt; farmers and admins (Farmer view) use it. The Master Admin has no farmer features.
  if (role === 'master_admin') return null;

  async function run() {
    if (role === 'guest') return setPromptOpen(true);
    setBusy(true);
    setError(null);
    try {
      setCheck(await checkPlanting(crop.crop_id));
    } catch (problem) {
      const code = problem instanceof ApiError ? problem.code : 'unknown';
      setError(code === 'network' ? t('common.needsInternet') : problem instanceof ApiError ? problem.message : t('errors.unknown'));
    }
    setBusy(false);
  }

  const name = cropName(crop, language);

  return (
    <Card style={{ gap: spacing.sm }}>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.sm }}>
        <AppText variant="heading">{t('weather.plantingCheck')}</AppText>
        {check?.available ? <Tag label={t(weatherResultKey[check.result])} tone={resultTone[check.result]} /> : null}
      </View>

      {check === null ? (
        <AppText variant="small" muted>
          {t('weather.plantingCheckIntro')}
        </AppText>
      ) : !check.available ? (
        <AppText>{t('weather.notAvailable')}</AppText>
      ) : (
        <View accessibilityLiveRegion="polite" style={{ gap: spacing.xs }}>
          <AppText>
            {t('weather.nextDays', { count: check.days, min: check.temp_min, max: check.temp_max, rain: check.rain_total })}
          </AppText>
          <AppText style={{ fontWeight: '700' }}>{plantingReason(check, name, t)}</AppText>
          <ForecastNote forecastDate={check.forecast_date} outdated={check.outdated} />
        </View>
      )}

      {error ? <ErrorText text={error} /> : null}
      {check?.available === false ? null : (
        <BigButton
          variant="secondary"
          label={busy ? t('auth.pleaseWait') : check ? t('weather.checkAgain') : t('crop.checkPlanting')}
          onPress={run}
          disabled={busy}
        />
      )}

      <AccountPromptModal
        visible={promptOpen}
        feature="checkPlanting"
        returnToCropId={crop.crop_id}
        onClose={() => setPromptOpen(false)}
      />
    </Card>
  );
}

/** The sentence that explains the result. */
function plantingReason(
  check: Extract<PlantingCheck, { available: true }>,
  name: string,
  t: ReturnType<typeof useTranslation>['t'],
): string {
  if (check.result === 'Not Recommended') return t('weather.reason.storm');
  if (check.result === 'Recommended') return t('weather.reason.ideal', { crop: name });
  if (check.level === 'Caution') return t('weather.reason.caution');
  return t('weather.reason.notIdeal', { count: check.days_not_ideal, crop: name });
}
