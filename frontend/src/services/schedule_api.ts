import { apiClient } from './api_client';
import {
  CreateSchedulePayload,
  ScheduleItem,
  ScheduleTriggerResult,
} from '../types/schedule';

export const scheduleApi = {
  listSchedules: async (params?: {
    change_id?: string;
    is_active?: boolean;
    page?: number;
    page_size?: number;
    sync_temporal?: boolean;
  }): Promise<ScheduleItem[]> => {
    const res = await apiClient.get<ScheduleItem[]>('/schedules', { params });
    return res.data;
  },

  getSchedule: async (id: string): Promise<ScheduleItem> => {
    const res = await apiClient.get<ScheduleItem>(`/schedules/${id}`);
    return res.data;
  },

  createSchedule: async (payload: CreateSchedulePayload): Promise<ScheduleItem> => {
    const res = await apiClient.post<ScheduleItem>('/schedules', payload);
    return res.data;
  },

  patchSchedule: async (
    id: string,
    payload: Partial<CreateSchedulePayload>
  ): Promise<ScheduleItem> => {
    const res = await apiClient.patch<ScheduleItem>(`/schedules/${id}`, payload);
    return res.data;
  },

  toggleSchedule: async (id: string, isActive: boolean): Promise<ScheduleItem> => {
    return scheduleApi.patchSchedule(id, { is_active: isActive });
  },

  pauseSchedule: async (id: string): Promise<ScheduleItem> => {
    return scheduleApi.toggleSchedule(id, false);
  },

  unpauseSchedule: async (id: string): Promise<ScheduleItem> => {
    return scheduleApi.toggleSchedule(id, true);
  },


  triggerSchedule: async (id: string): Promise<ScheduleTriggerResult> => {
    const res = await apiClient.post<ScheduleTriggerResult>(`/schedules/${id}/trigger`);
    return res.data;
  },

  deleteSchedule: async (id: string): Promise<void> => {
    await apiClient.delete(`/schedules/${id}`);
  },
};
