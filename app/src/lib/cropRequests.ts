/**
 * Suggest a Crop (UC7), admin side: the Crop Requests page (wf_12).
 * Suggestions with the same crop name come grouped from the backend as one request with a farmer count
 * (docs/changes-from-labs.md C21). Approving happens by saving the crop ("Approve and add", C22).
 */
import { apiGet, apiPost } from './api';
import type { SuggestionStatus } from './suggestions';

export type CropRequest = {
  crop_name: string;
  status: SuggestionStatus;
  suggestion_ids: number[];
  farmers: number;
  first_submitted_at: string;
  last_submitted_at: string;
  notes: string[];
  rejection_reason: string | null;
  crop_id: number | null;
};

export function loadCropRequests(): Promise<{ pending: CropRequest[]; reviewed: CropRequest[] }> {
  return apiGet('/suggestions/requests');
}

export function rejectCropRequest(suggestionIds: number[], reason: string): Promise<{ rejected: number }> {
  return apiPost('/suggestions/reject', { suggestion_ids: suggestionIds, reason });
}
