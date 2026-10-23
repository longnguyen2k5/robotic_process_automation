import { executionApi } from './execution_api';
import { PlanCreateRequest, PlanDispatchResponse } from '../types/dispatcher';

export const dispatcherApi = {
  dispatchPlan: async (payload: PlanCreateRequest): Promise<PlanDispatchResponse> => {
    const res = await executionApi.dispatch({
      blueprint_id: payload.blueprint_id,
      inputs: payload.inputs,
      run_name: payload.run_name,
      options_override: payload.options_override,
    });
    const item = res.items[0] || {};
    return {
      workflow_id: item.workflow_id || '',
      blueprint_id: item.blueprint_id || payload.blueprint_id,
      run_name: item.run_name || '',
      status: item.status || 'RUNNING',
      dispatched_at: item.dispatched_at || new Date().toISOString(),
      message: item.message || '',
    };
  },
};

