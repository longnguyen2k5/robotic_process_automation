export interface PlanCreateRequest {
  blueprint_id: string;
  run_name?: string;
  inputs: Record<string, any>;
  options_override?: Record<string, any>;
}

export interface PlanDispatchResponse {
  workflow_id: string;
  blueprint_id: string;
  run_name?: string;
  status: string;
  dispatched_at: string;
  message: string;
}
