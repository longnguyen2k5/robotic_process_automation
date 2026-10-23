export interface ChangeLastRun {
  run_id: string;
  workflow_id: string;
  status: string;
  started_at: string;
  ended_at?: string | null;
}

export interface ChangeItem {
  id: string;
  name: string;
  description?: string | null;
  blueprint_id: string;
  inputs: Record<string, any>;
  options_override?: Record<string, any> | null;
  tags: string[];
  created_at: string;
  updated_at: string;
  last_run?: ChangeLastRun | null;
}

export interface ChangeCreatePayload {
  name: string;
  blueprint_id: string;
  inputs: Record<string, any>;
  description?: string;
  options_override?: Record<string, any>;
  tags?: string[];
}

export interface ChangeUpdatePayload {
  name?: string;
  description?: string;
  inputs?: Record<string, any>;
  options_override?: Record<string, any>;
  tags?: string[];
}

export interface ChangeListResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: ChangeItem[];
}

export interface BatchDispatchItem {
  change_id: string;
  change_name: string;
  blueprint_id: string;
  workflow_id?: string | null;
  run_name?: string | null;
  status: 'DISPATCHED' | 'FAILED' | 'RUNNING' | 'COMPLETED' | 'SUCCESS' | string;
  message?: string | null;
  error_message?: string | null;
}

export interface BatchDispatchResponse {
  total: number;
  successful_count: number;
  failed_count: number;
  batch_id?: string | null;
  items: BatchDispatchItem[];
}
