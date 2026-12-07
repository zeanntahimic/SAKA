/**
 * Alerts (wireframe wf_07): the user's notifications, newest first, grouped Today / Yesterday / Earlier,
 * with filters All / Weather / Harvest / Season. Tapping one opens its screen (open_target).
 * Harvest reminders (UC5) show here even when the phone cannot get push (Expo Go).
 * Storm alerts, advisories and all-clears (UC12) show under Weather; planting season alerts (UC11) under Season.
 * An SMS alert that failed 3 times (UC10) shows as an "SMS not sent" alert and, for 3 days, as the
 * "We couldn't text you this alert..." banner at the top.
 */
import { router, useFocusEffect, type Href } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { ChoiceChips } from '@/components/ChoiceChips';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { cardShadow, colors, minTouchSize, radii, spacing } from '@/components/theme';
import { addDays, todayIso, toIsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { markAlertsSeen } from '@/lib/newAlerts';
import { supabase } from '@/lib/supabase';
import { useSession } from '@/state/session';

type Notification = {
  notification_id: number;
  notification_type: string;
  message: string;
  send_time: string;
  open_target: string | null;
};

type Filter = 'all' | 'weather' | 'harvest' | 'season';

/** Which filter each notification type belongs to (CLAUDE.md "Notifications"). */
const FILTER_OF: Record<string, Filter> = {
  'harvest reminder': 'harvest',
  'auto-clear warning': 'harvest',
  'auto-cleared': 'harvest',
  'harvest date changed': 'harvest',
  'storm alert': 'weather',
  'storm advisory': 'weather',
  'all-clear': 'weather',
  'weather check result': 'weather',
  'season alert': 'season',
};

const SHOWN = 100;
const SMS_FAILURE = 'sms failure';
const BANNER_DAYS = 3;

export default function AlertsScreen() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [items, setItems] = useState<Notification[] | null>(null);
  const [offline, setOffline] = useState(false);
  const [filter, setFilter] = useState<Filter>('all');

  const load = useCallback(() => {
    if (!userId) return;
    Promise.resolve(
      supabase
        .from('notifications')
        .select('notification_id, notification_type, message, send_time, open_target')
        .eq('user_id', userId)
        .eq('status', 'Sent')
        .order('send_time', { ascending: false })
        .limit(SHOWN),
    ).then(({ data, error }) => {
      setOffline(!!error);
      if (!error) {
        setItems((data ?? []) as Notification[]);
        markAlertsSeen(userId); // the red count on the Home bell goes back to 0
      }
    });
  }, [userId]);

  useFocusEffect(load);

  const shown = (items ?? []).filter((item) => filter === 'all' || FILTER_OF[item.notification_type] === filter);
  const today = todayIso();
  const yesterday = addDays(today, -1);
  const bannerSince = addDays(today, -BANNER_DAYS);
  const smsFailed = (items ?? []).some(
    (item) => item.notification_type === SMS_FAILURE && toIsoDate(new Date(item.send_time)) >= bannerSince,
  );
  const groups: { label: string; items: Notification[] }[] = [];
  for (const item of shown) {
    const day = toIsoDate(new Date(item.send_time));
    const label = day === today ? t('common.today') : day === yesterday ? t('alerts.yesterday') : t('alerts.earlier');
    const last = groups[groups.length - 1];
    if (last?.label === label) last.items.push(item);
    else groups.push({ label, items: [item] });
  }

  return (
    <Screen>
      <BackHeader title={t('alerts.title')} />
      <ChoiceChips
        accessibilityLabel={t('alerts.filter')}
        options={(['all', 'weather', 'harvest', 'season'] as const).map((value) => ({ value, label: t(`alerts.filters.${value}`) }))}
        selected={filter}
        onChange={setFilter}
      />

      {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
      {smsFailed ? <OfflineBanner text={t('alerts.smsFailedBanner')} /> : null}

      {items === null && !offline ? (
        <AppText muted>{t('crops.loading')}</AppText>
      ) : items !== null && shown.length === 0 ? (
        <AppText muted style={{ textAlign: 'center' }}>
          {filter === 'all' ? t('alerts.none') : t('alerts.noneForFilter')}
        </AppText>
      ) : (
        groups.map((group) => (
          <View key={group.label} style={{ gap: spacing.sm }}>
            <AppText variant="small" muted style={{ fontWeight: '700', textTransform: 'uppercase' }}>
              {group.label}
            </AppText>
            {group.items.map((item) => (
              <AlertRow key={item.notification_id} item={item} today={today} />
            ))}
          </View>
        ))
      )}
    </Screen>
  );
}

function AlertRow({ item, today }: { item: Notification; today: string }) {
  const { t } = useTranslation();
  const sent = new Date(item.send_time);
  const time =
    toIsoDate(sent) === today
      ? `${sent.getHours() % 12 || 12}:${String(sent.getMinutes()).padStart(2, '0')} ${sent.getHours() < 12 ? 'AM' : 'PM'}`
      : formatDay(toIsoDate(sent), t);
  const target = item.open_target;

  return (
    <Pressable
      accessibilityRole={target ? 'button' : undefined}
      disabled={!target}
      onPress={() => target && router.navigate(target as Href)}
      style={styles.row}>
      <View style={{ flex: 1, gap: 2 }}>
        <AppText style={{ fontWeight: '700' }}>
          {t(`alerts.type.${item.notification_type}`, { defaultValue: t('alerts.type.other') })}
        </AppText>
        <AppText variant="small">{item.message}</AppText>
      </View>
      <AppText variant="small" muted>
        {time}
      </AppText>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
});
