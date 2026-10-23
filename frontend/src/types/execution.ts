export interface StepIterationResult {
  id: string;
  loop_index: number;
  loop_item_repr: string;
  status: string;
  duration_ms: number;
  error_code?: string;
  error_message?: string;
  extracted_data?: any;
}

export interface StepResult {
  id: string;
  step_order: number;
  step_id: string;
  status: string;
  duration_ms: number;
  assigned_data?: any;
  error_code?: string;
  error_message?: string;
  iterations: StepIterationResult[];
}

export interface ActionResult {
  id: string;
  action_name: string;
  action_id: string;
  execution_order: number;
  status: string;
  error_type?: string;
  error_code?: string;
  error_message?: string;
  outputs?: Record<string, any>;
  has_crossed_commit_point: boolean;
  duration_ms: number;
  screenshot_url?: string;
  video_url?: string;
  trace_url?: string;
  step_results: StepResult[];
}

export interface PlanRunListItem {
  id: string;
  workflow_id: string;
  blueprint_id: string;
  run_name?: string;
  status: string;
  total_duration_ms: number;
  is_fallback: boolean;
  fallback_blueprint_id?: string;
  triggered_by?: string;
  change_id?: string | null;
  schedule_id?: string | null;
  batch_id?: string | null;
  started_at: string;
  ended_at?: string;
  failed_action_id?: string;
  error_message?: string;
}

export interface PlanRunListPagination {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: PlanRunListItem[];
}

export interface PlanRunDetail extends PlanRunListItem {
  inputs?: Record<string, any>;
  final_context?: Record<string, any>;
  action_results: ActionResult[];
}

export interface WorkflowSnapshot {
  id: string;
  workflow_id: string;
  plan_run_id?: string;
  query_type: string;
  status?: string;
  current_node_name?: string;
  progress_percent?: number;
  context_snapshot?: Record<string, any>;
  payload?: Record<string, any>;
  queried_at: string;
}

export interface SyncExecutionResult {
  success: boolean;
  workflow_id: string;
  status: string;
  plan_run_id?: string;
  synced_actions_count: number;
  is_live_snapshot: boolean;
  error_message?: string;
}

export interface UnifiedDispatchPayload {
  change_ids?: string[];
  blueprint_id?: string;
  inputs?: Record<string, any>;
  options_override?: Record<string, any>;
  dry_run?: boolean;
  run_name?: string;
  triggered_by?: string;
  task_queue?: string;
}

export interface DispatchItemResult {
  change_id?: string | null;
  change_name?: string | null;
  blueprint_id: string;
  workflow_id?: string | null;
  run_name?: string | null;
  status: string;
  dry_run: boolean;
  dispatched_at: string;
  message?: string | null;
  error_message?: string | null;
}

export interface UnifiedDispatchResponse {
  total: number;
  successful_count: number;
  failed_count: number;
  batch_id?: string | null;
  items: DispatchItemResult[];
}

