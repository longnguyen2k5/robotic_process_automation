import { apiClient } from './api_client';
import {
  PlanRunDetail,
  PlanRunListItem,
  PlanRunListPagination,
  SyncExecutionResult,
  UnifiedDispatchPayload,
  UnifiedDispatchResponse,
  WorkflowSnapshot,
} from '../types/execution';

export interface ExecutionFilterParams {
  blueprint_id?: string;
  status?: string;
  workflow_id?: string;
  run_name?: string;
  change_id?: string;
  batch_id?: string;
  page?: number;
  page_size?: number;
}

export const executionApi = {
  // Cổng kích hoạt thực thi duy nhất (Unified Dispatch)
  dispatch: async (payload: UnifiedDispatchPayload): Promise<UnifiedDispatchResponse> => {
    const res = await apiClient.post<UnifiedDispatchResponse>('/executions/dispatch', payload);
    return res.data;
  },

  // Lấy danh sách lượt chạy có phân trang
  listExecutions: async (params?: ExecutionFilterParams): Promise<PlanRunListPagination> => {
    const res = await apiClient.get<PlanRunListPagination>('/executions', { params });
    return res.data;
  },

  // Lấy chi tiết toàn bộ cây thực thi thông minh (nhận diện cả Run ID lẫn Workflow ID)
  getExecutionDetail: async (id: string): Promise<PlanRunDetail> => {
    const res = await apiClient.get<PlanRunDetail>(`/executions/${id}`);
    return res.data;
  },

  // Lấy chi tiết lượt chạy theo Temporal Workflow ID (tương thích ngược)
  getExecutionByWorkflowId: async (workflowId: string): Promise<PlanRunDetail> => {
    return executionApi.getExecutionDetail(workflowId);
  },

  // Lấy danh sách snapshot tiến độ realtime của Workflow
  getWorkflowSnapshots: async (workflowId: string): Promise<WorkflowSnapshot[]> => {
    const res = await apiClient.get<WorkflowSnapshot[]>(`/executions/${workflowId}/snapshots`);

    return res.data;
  },

  // Kích hoạt đồng bộ thủ công từ Temporal sang DB
  syncExecution: async (
    workflowId: string,
    syncMode: 'AUTO' | 'LIVE_SNAPSHOT' | 'FINAL_RESULT' = 'AUTO'
  ): Promise<SyncExecutionResult> => {
    const res = await apiClient.post<SyncExecutionResult>(`/executions/${workflowId}/sync`, {
      sync_mode: syncMode,
      triggered_by: 'portal_ui',
    });
    return res.data;
  },

  // Lấy danh sách lượt chạy theo batch_id
  getBatchExecutions: async (batchId: string): Promise<PlanRunListItem[]> => {
    const res = await apiClient.get<PlanRunListItem[]>(`/executions/batch/${batchId}`);
    return res.data;
  },
};

