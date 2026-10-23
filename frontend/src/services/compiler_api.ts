import { apiClient } from './api_client';
import {
  ActionSymbolItem,
  BlueprintInspectionResponse,
  BlueprintListItem,
  StepSymbolItem,
  ValidationResult,
} from '../types/compiler';

export const compilerApi = {
  // Lấy danh sách Blueprint có trong kho GitOps
  listBlueprints: async (): Promise<BlueprintListItem[]> => {
    const res = await apiClient.get<BlueprintListItem[]>('/compiler/blueprints');
    return res.data;
  },

  // Phân tích Blueprint để sinh Form nhập liệu
  inspectBlueprint: async (blueprintId: string): Promise<BlueprintInspectionResponse> => {
    const res = await apiClient.get<BlueprintInspectionResponse>(
      `/compiler/blueprints/${blueprintId}/inspect`
    );
    return res.data;
  },

  // Lấy toàn bộ cây phân giải chi tiết của Blueprint
  getParsedBlueprint: async (blueprintId: string): Promise<any> => {
    const res = await apiClient.get<any>(
      `/compiler/blueprints/${blueprintId}/parsed`
    );
    return res.data;
  },

  // Validate Step Schema (nhận cả string JSON hoặc native JSON object)
  validateStep: async (content: any): Promise<ValidationResult> => {
    const res = await apiClient.post<ValidationResult>('/compiler/validate/step', {
      content,
    });
    return res.data;
  },

  // Validate Action Schema
  validateAction: async (content: any): Promise<ValidationResult> => {
    const res = await apiClient.post<ValidationResult>('/compiler/validate/action', {
      content,
    });
    return res.data;
  },

  // Validate Blueprint Schema
  validateBlueprint: async (content: any, blueprintId?: string): Promise<ValidationResult> => {
    const res = await apiClient.post<ValidationResult>('/compiler/validate/blueprint', {
      content,
      blueprint_id: blueprintId,
    });
    return res.data;
  },

  // Validate Target Schema (WebTarget hoặc AppTarget)
  validateTarget: async (content: any): Promise<ValidationResult> => {
    const res = await apiClient.post<ValidationResult>('/compiler/validate/target', {
      content,
    });
    return res.data;
  },

  // Validate Launch Config Schema
  validateLaunchConfig: async (content: any): Promise<ValidationResult> => {
    const res = await apiClient.post<ValidationResult>('/compiler/validate/launch-config', {
      content,
    });
    return res.data;
  },

  // Lấy JSON Schema thời gian thực từ Pydantic Model
  getSchema: async (artifactType: string): Promise<{ artifact_type: string; format: string; json_schema: any }> => {
    const res = await apiClient.get<{ artifact_type: string; format: string; json_schema: any }>(
      `/compiler/schemas/${artifactType}`
    );
    return res.data;
  },

  // Lấy danh sách Step Symbols và các biến placeholder dynamic
  listStepSymbols: async (): Promise<StepSymbolItem[]> => {
    const res = await apiClient.get<StepSymbolItem[]>('/compiler/symbols/steps');
    return res.data;
  },

  // Lấy danh sách Action Symbols và các trường inputs/outputs
  listActionSymbols: async (): Promise<ActionSymbolItem[]> => {
    const res = await apiClient.get<ActionSymbolItem[]>('/compiler/symbols/actions');
    return res.data;
  },

  // Làm mới cache symbols tại backend
  invalidateSymbolsCache: async (symbolType: string = 'all'): Promise<{ status: string; message: string }> => {
    const res = await apiClient.post<{ status: string; message: string }>('/compiler/symbols/invalidate', null, {
      params: { symbol_type: symbolType },
    });
    return res.data;
  },
};

