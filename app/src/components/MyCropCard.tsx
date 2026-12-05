/** One planted crop in My Crops (wireframe wf_05, Figma draft "05 My Crops"), with "Check harvest" (UC9). */
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { cropName } from '@/lib/cropText';
import type { IsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import type { MyCropEntry } from '@/lib/myCropsCopy';
import { percentGrown, stageOf, type MyCropStage } from '@/lib/myCropStage';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ProgressBar } from './ProgressBar';
import { Tag } from './Tag';
import { colors, radii, spacing } from './theme';

const stageTone: Record<MyCropStage, 'beige' | 'orange' | 'green' | 'red'> = {
  growing: 'beige',
  'early window': 'orange',
  ready: 'green',
  'auto-clear warning': 'red',
};

type Props = {
  entry: MyCropEntry;
  today: IsoDate;
  busy: boolean;
  onEditDate: () => void;
  onRemove: () => void;
  onHarvested: () => void;
  onCheckHarvest: () => void;
};

export function MyCropCard({ entry, today, busy, onEditDate, onRemove, onHarvested, onCheckHarvest }: Props) {
  const { t } = useTranslation();
  const { language } = useSettings();
  const stage = stageOf(entry, today);
  const percent = percentGrown(entry, today);
  const name = entry.crop ? cropName(entry.crop, language) : t('myCrops.unknownCrop');
  const hidden = entry.crop?.is_hidden ?? false;

  return (
    <Card style={{ gap: spacing.sm + 2 }}>
      <View style={styles.top}>
        <View style={styles.picture}>
          <AppText variant="heading" style={{ color: colors.onPrimary }}>
            {name.charAt(0).toUpperCase()}
          </AppText>
        </View>
        <View style={{ flex: 1, gap: 2 }}>
          <AppText variant="heading">{name}</AppText>
          <AppText variant="small" muted>
            {t('myCrops.planted', { date: formatDay(entry.planting_date, t) })}
          </AppText>
          {/* Hidden crops stay in My Crops (CLAUDE.md "Hidden crops"). */}
          {hidden ? <Tag label={t('crop.notAvailable')} tone="beige" /> : null}
          {/* Under the name, not beside it: some stage words are long in Cebuano. */}
          <Tag label={t(`myCrops.stage.${stage}`)} tone={stageTone[stage]} />
        </View>
      </View>

      <ProgressBar percent={percent} color={stage === 'growing' ? colors.primary : colors.warning} />
      <View style={styles.between}>
        <AppText variant="small" muted>
          {t('myCrops.percentGrown', { percent })}
        </AppText>
        <AppText variant="small">
          {t('myCrops.estHarvest')} <AppText variant="small" style={{ fontWeight: '700' }}>{formatDay(entry.estimated_harvest_date, t)}</AppText>
        </AppText>
      </View>

      <BigButton label={t('myCrops.checkHarvest')} onPress={onCheckHarvest} disabled={busy} />
      <View style={styles.buttons}>
        {stage !== 'growing' ? (
          <View style={{ flexGrow: 1 }}>
            <BigButton variant="secondary" label={t('myCrops.harvested')} onPress={onHarvested} disabled={busy} />
          </View>
        ) : null}
        <View style={{ flexGrow: 1 }}>
          <BigButton variant="secondary" label={t('myCrops.editDate')} onPress={onEditDate} disabled={busy} />
        </View>
        <View style={{ flexGrow: 1 }}>
          <BigButton variant="link" label={t('common.remove')} onPress={onRemove} disabled={busy} />
        </View>
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md },
  picture: {
    width: 52,
    height: 52,
    borderRadius: radii.input,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  between: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xs },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
});
