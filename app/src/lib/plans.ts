/**
 * AI Planning Assistant, app side (UC8). The backend (backend/business/ai_planning.py) gets the forecast,
 * asks the AI (Qwen first, Gemma as backup), and saves the plan; the app only shows it.
 * Needs internet. Plans are always in English for now (plan_language = 'English').
 */
import { apiGet, apiPost } from './api';
import type { IsoDate } from './dates';

export type PlanStep = { date: IsoDate; title: string; detail: string };

export type PlantingPlan = {
  plan_id: number;
  crop_id: number;
  name_english: string | null;
  name_cebuano: string | null;
  summary: string;
  planting_date: IsoDate;
  steps: PlanStep[];
  expected_harvest_date: IsoDate;
  /** When the forecast used for the plan was retrieved (ISO date and time). */
  forecast_date: string;
  created_at: string;
  plan_language: 'English';
  /** Only right after generating: true when the last saved forecast was used. */
  outdated?: boolean;
};

/** "Generate Planting Plan" or "New plan for new weather": replaces the old plan for this crop. */
export function generatePlan(cropId: number): Promise<PlantingPlan> {
  return apiPost<PlantingPlan>('/plans', { crop_id: cropId });
}

/** The farmer's saved plans, newest first. */
export function listPlans(): Promise<PlantingPlan[]> {
  return apiGet<PlantingPlan[]>('/plans');
}

export function getPlan(planId: number): Promise<PlantingPlan> {
  return apiGet<PlantingPlan>(`/plans/${planId}`);
}
