/**
 * AI Planner page (UC8): the farmer's saved planting plans, newest first.
 * "Plan Another Crop" opens crop search; a crop's "Generate Planting Plan" button makes a new plan.
 * No plans -> "No saved plans yet."
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { formatDay } from '@/lib/formatDay';
import { listPlans, type PlantingPlan } from '@/lib/plans';
import { useSettings } from '@/state/settings';

export default function PlannerScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const [plans, setPlans] = useState<PlantingPlan[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Reload whenever the tab is shown, so a plan made from crop details appears here.
  useFocusEffect(
    useCallback(() => {
      setError(null);
      listPlans()
        .then(setPlans)
        .catch((problem) =>
          setError(problem instanceof ApiError && problem.code === 'network' ? t('common.needsInternet') : t('errors.unknown')),
        );
    }, [t]),
  );

  return (
    <Screen title={t('nav.aiPlanner')}>
      <AppText muted>{t('ai.intro')}</AppText>

      {error ? (
        <ErrorText text={error} />
      ) : plans === null ? (
        <AppText muted>{t('common.loading')}</AppText>
      ) : plans.length === 0 ? (
        <AppText muted>{t('ai.empty')}</AppText>
      ) : (
        plans.map((plan) => {
          const name = (language === 'Cebu-Bisaya' ? plan.name_cebuano : plan.name_english) ?? '';
          return (
            <Pressable
              key={plan.plan_id}
              accessibilityRole="button"
              accessibilityLabel={name}
              onPress={() =>
                router.push({ pathname: '/farmer/planner/plan', params: { planId: String(plan.plan_id) } })
              }>
              <Card style={{ gap: spacing.xs }}>
                <AppText variant="heading">{name}</AppText>
                <AppText>{t('ai.plantOn', { date: formatDay(plan.planting_date, t) })}</AppText>
                <AppText>{t('ai.expectedHarvest', { date: formatDay(plan.expected_harvest_date, t) })}</AppText>
                <AppText variant="small" muted>
                  {t('ai.createdAt', { date: formatDay(plan.created_at.slice(0, 10), t) })}
                </AppText>
              </Card>
            </Pressable>
          );
        })
      )}

      <View style={{ marginTop: spacing.sm }}>
        <BigButton variant="secondary" label={t('ai.planAnother')} onPress={() => router.navigate('/farmer/crops')} />
      </View>
    </Screen>
  );
}
