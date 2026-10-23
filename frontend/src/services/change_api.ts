import { apiClient } from './api_client';
import {
  BatchDispatchItem,
  BatchDispatchResponse,
  ChangeCreatePayload,
  ChangeItem,
  ChangeListResponse,
  ChangeUpdatePayload,
} from '../types/change';

export const changeApi = {
  createChange: async (payload: ChangeCreatePayload): Promise<ChangeItem> => {
    const res = await apiClient.post<ChangeItem>('/changes', payload);
    return res.data;
  },

  listChanges: async (params?: {
    search?: string;
    blueprint_id?: string;
    tag?: string;
    page?: number;
    page_size?: number;
  }): Promise<ChangeListResponse> => {
    const res = await apiClient.get<ChangeListResponse>('/changes', { params });
    return res.data;
  },

  getChange: async (id: string): Promise<ChangeItem> => {
    const res = await apiClient.get<ChangeItem>(`/changes/${id}`);
    return res.data;
  },

  updateChange: async (id: string, payload: ChangeUpdatePayload): Promise<ChangeItem> => {
    const res = await apiClient.put<ChangeItem>(`/changes/${id}`, payload);
    return res.data;
  },

  deleteChange: async (id: string): Promise<void> => {
    await apiClient.delete(`/changes/${id}`);
  },

  dispatchBatch: async (
    change_ids: string[],
    triggered_by: string = 'api_user'
  ): Promise<BatchDispatchResponse> => {
    const res = await apiClient.post<BatchDispatchResponse>('/executions/dispatch', {
      change_ids,
      triggered_by,
      dry_run: false,
    });
    return res.data;
  },

  dispatchSingle: async (
    change_id: string,
    options?: { dry_run?: boolean; triggered_by?: string }
  ): Promise<BatchDispatchItem> => {
    const res = await apiClient.post<{ items: BatchDispatchItem[] }>('/executions/dispatch', {
      change_ids: [change_id],
      dry_run: options?.dry_run ?? false,
      triggered_by: options?.triggered_by ?? 'api_user',
    });
    return res.data.items[0];
  },

};
