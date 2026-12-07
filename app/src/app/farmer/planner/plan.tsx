/**
 * Planting Plan (UC8, wireframe wf_06). Opened two ways:
 *   ?planId=N   a saved plan from the AI Planner page
 *   ?cropId=N   "Generate Planting Plan" on crop details: a new plan is made first
 * Shows the crop with "Change", "Your plan in short", the forecast and created dates, the steps from
 * soil preparation to harvest, "New plan for new weather" (replaces this plan) and the AI disclaimer.
 */
import { router, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ErrorText } from '@/components/ErrorText';
import { ForecastNote } from '@/components/ForecastNote';
import { Screen } from '@/components/Screen';
import { colors, minTouchSize, radii, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { formatDay } from '@/lib/formatDay';
import { generatePlan, getPlan, type PlantingPlan } from '@/lib/plans';
import { useSettings } from '@/state/settings';

export default function PlanScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const params = useLocalSearchParams<{ planId?: string; cropId?: string }>();
  const [plan, setPlan] = useState<PlantingPlan | null>(null);
  // Opened from crop details: a plan is being made from the start.
  const [busy, setBusy] = useState(Boolean(params.cropId));
  const [error, setError] = useState<string | null>(null);

  const showProblem = useCallback(
    (problem: unknown) => {
      if (problem instanceof ApiError && problem.code === 'network') return setError(t('common.needsInternet'));
      if (problem instanceof ApiError && problem.code === 'plan_failed') return setError(t('ai.failed'));
      setError(problem instanceof ApiError ? problem.message : t('errors.unknown'));
    },
    [t],
  );

  const makePlan = useCallback(
    async (cropId: number) => {
      setBusy(true);
      setError(null);
      try {
        setPlan(await generatePlan(cropId));
      } catch (problem) {
        showProblem(problem);
      }
      setBusy(false);
    },
    [showProblem],
  );

  useEffect(() => {
    if (params.cropId) {
      generatePlan(Number(params.cropId))
        .then(setPlan)
        .catch(showProblem)
        .finally(() => setBusy(false));
    } else if (params.planId) {
      getPlan(Number(params.planId)).then(setPlan).catch(showProblem);
    }
  }, [params.cropId, params.planId, showProblem]);

  const cropId = plan?.crop_id ?? (params.cropId ? Number(params.cropId) : null);
  const name = plan ? ((language === 'Cebu-Bisaya' ? plan.name_cebuano : plan.name_english) ?? '') : '';

  return (
    <Screen>
      <BackHeader title={t('ai.title')} />

      {plan ? (
        <Card style={styles.cropRow}>
          <View style={{ flex: 1 }}>
            <AppText variant="heading">{name}</AppText>
            <AppText variant="small" muted>
              {t('ai.planFor')}
            </AppText>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t('ai.planAnother')}
            onPress={() => router.navigate('/farmer/crops')}
            style={styles.changeButton}>
            <AppText style={{ fontWeight: '700' }}>{t('ai.change')}</AppText>
          </Pressable>
        </Card>
      ) : null}

      {busy ? (
        <AppText muted accessibilityLiveRegion="polite">
          {t('ai.generating')}
        </AppText>
      ) : null}
      {error ? <ErrorText text={error} /> : null}
      {!plan && !busy && !error ? <AppText muted>{t('common.loading')}</AppText> : null}

      {plan && !busy ? (
        <>
          <Card style={{ gap: spacing.xs }}>
            <AppText variant="heading">{t('ai.inShort')}</AppText>
            <AppText>{plan.summary}</AppText>
            <AppText style={{ fontWeight: '700' }}>
              {t('ai.expectedHarvest', { date: formatDay(plan.expected_harvest_date, t) })}
            </AppText>
            <ForecastNote forecastDate={plan.forecast_date} outdated={plan.outdated ?? false} />
            <AppText variant="small" muted>
              {t('ai.createdAt', { date: formatDay(plan.created_at.slice(0, 10), t) })}
            </AppText>
          </Card>

          <View accessibilityRole="list" style={{ gap: spacing.md }}>
            <AppText variant="heading" accessibilityRole="header">
              {t('ai.steps')}
            </AppText>
            {plan.steps.map((step, index) => (
              <View key={`${step.date}-${index}`} style={styles.step} accessible>
                <View style={styles.dot} />
                <View style={{ flex: 1, gap: 2 }}>
                  <AppText variant="small" muted>
                    {formatDay(step.date, t)}
                  </AppText>
                  <AppText style={{ fontWeight: '700' }}>{step.title}</AppText>
                  {step.detail ? <AppText variant="small">{step.detail}</AppText> : null}
                </View>
              </View>
            ))}
          </View>

          <AppText variant="small" muted>
            {t('ai.disclaimer')}
          </AppText>
          {language === 'Cebu-Bisaya' ? (
            <AppText variant="small" muted>
              {t('ai.englishOnly')}
            </AppText>
          ) : null}
        </>
      ) : null}

      {cropId !== null && !busy ? (
        <BigButton
          variant={error ? 'primary' : 'secondary'}
          label={error ? t('common.tryAgain') : t('ai.newPlanForWeather')}
          onPress={() => makePlan(cropId)}
        />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  cropRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  changeButton: {
    minHeight: minTouchSize,
    paddingHorizontal: spacing.md,
    justifyContent: 'center',
    borderRadius: radii.chip,
    borderWidth: 1,
    borderColor: colors.primary,
  },
  step: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start' },
  dot: { width: 14, height: 14, marginTop: 4, borderRadius: 7, borderWidth: 2, borderColor: colors.primary },
});
