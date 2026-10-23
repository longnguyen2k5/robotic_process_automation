export type ScheduleType = 'CRON' | 'INTERVAL' | 'ONE_OFF';
export type OverlapPolicy = 'SKIP' | 'BUFFER_ONE' | 'CANCEL_OTHER';

export interface ScheduleItem {
  id: string;
  name: string;
  description?: string | null;
  blueprint_id: string;
  change_id?: string | null;
  change_name?: string | null;
  inputs: Record<string, any>;
  options_override?: Record<string, any> | null;
  task_queue: string;
  temporal_schedule_id: string;
  schedule_type: ScheduleType;
  cron_expression?: string | null;
  interval_seconds?: number | null;
  one_off_target_time?: string | null;
  overlap_policy: OverlapPolicy;
  is_active: boolean;
  last_run_at?: string | null;
  next_run_at?: string | null;
  latest_workflow_id?: string | null;
  latest_run_status?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CreateSchedulePayload {
  name: string;
  description?: string;
  blueprint_id: string;
  change_id?: string;
  inputs?: Record<string, any>;
  options_override?: Record<string, any>;
  task_queue?: string;
  schedule_type?: ScheduleType;
  cron_expression?: string;
  interval_seconds?: number;
  one_off_target_time?: string;
  overlap_policy?: OverlapPolicy;
  is_active?: boolean;
}

export interface ScheduleTriggerResult {
  schedule_id: string;
  temporal_schedule_id: string;
  workflow_id?: string | null;
  message: string;
  triggered_at: string;
}
