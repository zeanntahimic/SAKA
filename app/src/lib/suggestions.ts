/**
 * Suggest a Crop (UC7), farmer side.
 * The farmer's own suggestions are read straight from Supabase (Row Level Security shows only their rows);
 * sending a suggestion and tapping "Noted!" go through the backend (backend/business/suggestions.py).
 */
import { apiPost } from './api';
import { supabase } from './supabase';

export type SuggestionStatus = 'Pending' | 'Approved' | 'Rejected';

export type MySuggestion = {
  suggestion_id: number;
  crop_name: string;
  notes: string | null;
  status: SuggestionStatus;
  rejection_reason: string | null;
  submitted_at: string;
  crop_id: number | null; // the crop that was added, when Approved
};

/** Translation key of each status ("suggest.status.*" in the team's files). */
export const statusKey: Record<SuggestionStatus, string> = {
  Pending: 'suggest.status.pending',
  Approved: 'suggest.status.approved',
  Rejected: 'suggest.status.rejected',
};

/** Translation key for each "can't send" reason the backend gives. */
export const suggestErrorKey: Record<string, string> = {
  name_required: 'suggest.nameRequired',
  crop_exists: 'suggest.alreadyExists',
  crop_hidden: 'suggest.notAvailable',
  already_suggested: 'suggest.alreadySuggested',
  too_long: 'suggest.tooLong',
  network: 'errors.network',
};

/** Newest first. Throws if Supabase cannot be reached. */
export async function loadMySuggestions(userId: string): Promise<MySuggestion[]> {
  const { data, error } = await supabase
    .from('crop_suggestions')
    .select('suggestion_id, crop_name, notes, status, rejection_reason, submitted_at, crop_id')
    .eq('farmer_id', userId)
    .order('submitted_at', { ascending: false });
  if (error) throw error;
  return (data ?? []) as MySuggestion[];
}

export function sendSuggestion(cropName: string, notes: string): Promise<{ suggestion: MySuggestion }> {
  return apiPost('/suggestions', { crop_name: cropName, notes });
}

/** The farmer tapped "Noted!" on a rejected suggestion: it is deleted. */
export function acknowledgeRejection(suggestionId: number): Promise<void> {
  return apiPost(`/suggestions/${suggestionId}/acknowledge`);
}
