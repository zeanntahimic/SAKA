/**
 * "Generate Planting Plan" on crop details (UC8): opens the Planting Plan screen, which asks the AI
 * for a plan for this crop. Guests see what the AI Planner offers plus Sign Up / Log In instead.
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useSession } from '@/state/session';

import { AccountPromptModal } from './AccountPrompt';
import { BigButton } from './BigButton';

export function PlanButton({ cropId }: { cropId: number }) {
  const { t } = useTranslation();
  const { role } = useSession();
  const [promptOpen, setPromptOpen] = useState(false);

  // Guests see a sign-up prompt; farmers and admins (Farmer view) use it. The Master Admin has no farmer features.
  if (role === 'master_admin') return null;

  function onPress() {
    if (role === 'guest') return setPromptOpen(true);
    router.push({ pathname: '/farmer/planner/plan', params: { cropId: String(cropId) } });
  }

  return (
    <>
      <BigButton variant="secondary" label={t('crop.generatePlan')} onPress={onPress} />
      <AccountPromptModal
        visible={promptOpen}
        feature="aiPlanner"
        returnToCropId={cropId}
        onClose={() => setPromptOpen(false)}
      />
    </>
  );
}
