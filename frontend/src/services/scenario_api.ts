export interface BlueprintActionSummary {
  name: string;
  action_id: string;
  stage?: number;
  has_compensate?: boolean;
}

export interface BlueprintItem {
  blueprint_id: string;
  path: string;
  domain: string;
  description: string;
  inputs: string[];
  outputs: string[];
  fallback_blueprint_id?: string;
  classification: Record<string, any>;
  actions_summary: {
    init: BlueprintActionSummary[];
    process: BlueprintActionSummary[];
    end: BlueprintActionSummary[];
    total_actions: number;
  };
  fallback_callers: string[];
  can_delete: boolean;
}

export interface ActionStepSummary {
  step_order: number;
  step_id: string;
  is_commit: boolean;
  assign_to?: string;
}

export interface ActionItem {
  action_id: string;
  path: string;
  domain: string;
  description: string;
  inputs: string[];
  outputs: string[];
  steps_summary: ActionStepSummary[];
  total_steps: number;
  callers: string[];
  callers_count: number;
  can_delete: boolean;
}

export interface StepItem {
  step_id: string;
  path: string;
  domain: string;
  type: string;
  description: string;
  summary: string;
  callers: string[];
  callers_count: number;
  can_delete: boolean;
}

export interface InventoryItem {
  item_id: string;
  path: string;
  domain: string;
  type: 'TARGET_WEB' | 'TARGET_APP' | 'LAUNCH_CONFIG';
  name: string;
  description: string;
  summary: string;
  callers: string[];
  callers_count: number;
  can_delete: boolean;
}

export interface CommitHistoryItem {
  sha: string;
  short_sha: string;
  message: string;
  author: string;
  date: string | null;
}

const API_BASE = '/api/v1/gitops/scenarios';

export const scenarioApi = {
  getDomains: async (): Promise<string[]> => {
    const res = await fetch(`${API_BASE}/domains`);
    if (!res.ok) throw new Error('Không thể tải danh sách domains');
    return res.json();
  },

  getBlueprints: async (domain?: string): Promise<BlueprintItem[]> => {
    const url = domain && domain !== 'ALL'
      ? `${API_BASE}/blueprints?domain=${encodeURIComponent(domain)}`
      : `${API_BASE}/blueprints`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Không thể tải danh sách Blueprints');
    return res.json();
  },

  getActions: async (domain?: string): Promise<ActionItem[]> => {
    const url = domain && domain !== 'ALL'
      ? `${API_BASE}/actions?domain=${encodeURIComponent(domain)}`
      : `${API_BASE}/actions`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Không thể tải danh sách Actions');
    return res.json();
  },

  getSteps: async (domain?: string): Promise<StepItem[]> => {
    const url = domain && domain !== 'ALL'
      ? `${API_BASE}/steps?domain=${encodeURIComponent(domain)}`
      : `${API_BASE}/steps`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Không thể tải danh sách Steps');
    return res.json();
  },

  getInventory: async (domain?: string, type?: string): Promise<InventoryItem[]> => {
    const params = new URLSearchParams();
    if (domain && domain !== 'ALL') params.append('domain', domain);
    if (type && type !== 'ALL') params.append('type', type);
    const queryString = params.toString();
    const url = queryString ? `${API_BASE}/inventory?${queryString}` : `${API_BASE}/inventory`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Không thể tải danh sách Inventory');
    return res.json();
  },

  getTargets: async (domain?: string, targetType?: 'ALL' | 'TARGET_WEB' | 'TARGET_APP'): Promise<InventoryItem[]> => {
    const all = await scenarioApi.getInventory(domain, targetType && targetType !== 'ALL' ? targetType : undefined);
    return all.filter((i) => i.type === 'TARGET_WEB' || i.type === 'TARGET_APP');
  },

  getLaunchConfigs: async (domain?: string): Promise<InventoryItem[]> => {
    return scenarioApi.getInventory(domain, 'LAUNCH_CONFIG');
  },

  getContent: async (path: string): Promise<{ path: string; id: string; domain: string; content: string }> => {
    const res = await fetch(`${API_BASE}/content?path=${encodeURIComponent(path)}`);
    if (!res.ok) throw new Error(`Không thể đọc nội dung file: ${path}`);
    return res.json();
  },

  getHistory: async (path: string): Promise<CommitHistoryItem[]> => {
    const res = await fetch(`${API_BASE}/history?path=${encodeURIComponent(path)}`);
    if (!res.ok) throw new Error(`Không thể đọc lịch sử file: ${path}`);
    return res.json();
  },

  getVersionContent: async (path: string, commitSha: string): Promise<{ path: string; commit_sha: string; content: string }> => {
    const res = await fetch(`${API_BASE}/version-content?path=${encodeURIComponent(path)}&commit_sha=${encodeURIComponent(commitSha)}`);
    if (!res.ok) throw new Error('Không thể đọc nội dung commit cũ');
    return res.json();
  },

  revertViaPR: async (payload: { path: string; commit_sha: string; author: string; comment?: string }): Promise<any> => {
    const res = await fetch(`${API_BASE}/revert`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Lỗi revert kịch bản' }));
      throw new Error(err.detail || 'Không thể tạo PR revert');
    }
    return res.json();
  },

  deleteScenario: async (path: string): Promise<any> => {
    const res = await fetch(`${API_BASE}?path=${encodeURIComponent(path)}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Lỗi xóa kịch bản' }));
      throw err;
    }
    return res.json();
  },
};
