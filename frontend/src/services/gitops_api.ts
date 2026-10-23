import { apiClient } from './api_client';
import {
  BranchInfo,
  FileChangeItem,
  FileTreeItem,
  GitCommitInfo,
  PRDiffResponse,
  PullRequest,
  StudioFileChangeItem,
} from '../types/gitops';

export const gitopsApi = {
  // 1. Quản lý nhánh
  listBranches: async (): Promise<BranchInfo[]> => {
    const res = await apiClient.get<BranchInfo[]>('/gitops/branches');
    return res.data;
  },

  createBranch: async (branchName: string, baseBranch: string = 'main'): Promise<BranchInfo> => {
    const res = await apiClient.post<BranchInfo>('/gitops/branches', {
      branch_name: branchName,
      base_branch: baseBranch,
    });
    return res.data;
  },

  deleteBranch: async (branchName: string, force: boolean = false): Promise<void> => {
    await apiClient.delete(`/gitops/branches/${branchName}`, { params: { force } });
  },

  getFileTree: async (branchName: string): Promise<FileTreeItem[]> => {
    const res = await apiClient.get<FileTreeItem[]>(`/gitops/branches/${branchName}/tree`);
    return res.data;
  },

  getFileContent: async (branchName: string, path: string): Promise<{ content: string }> => {
    const res = await apiClient.get<{ content: string }>(`/gitops/branches/${branchName}/file`, {
      params: { path },
    });
    return res.data;
  },

  getCommitHistory: async (branchName: string, limit: number = 10): Promise<GitCommitInfo[]> => {
    const res = await apiClient.get<GitCommitInfo[]>(`/gitops/branches/${branchName}/commits`, {
      params: { limit },
    });
    return res.data;
  },

  // 2. Quản lý Commits trực tiếp
  commitFiles: async (payload: {
    branch_name: string;
    files: FileChangeItem[];
    commit_message: string;
    author_name?: string;
  }): Promise<{ commit_sha: string; message: string }> => {
    const sanitizedPayload = {
      ...payload,
      files: (payload.files || []).map((f) => ({
        ...f,
        content:
          typeof f.content === 'string'
            ? f.content.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
            : f.content,
      })),
    };
    const res = await apiClient.post('/gitops/commits', sanitizedPayload);
    return res.data;
  },

  // 3. Quản lý Pull Requests
  listPRs: async (status?: string): Promise<PullRequest[]> => {
    const res = await apiClient.get<PullRequest[]>('/gitops/prs', {
      params: { status },
    });
    return res.data;
  },

  createPR: async (payload: {
    title: string;
    description: string;
    author: string;
    role?: string;
    branch_name?: string;
    files: StudioFileChangeItem[];
  }): Promise<PullRequest> => {
    const sanitizedPayload = {
      ...payload,
      files: (payload.files || []).map((f) => ({
        ...f,
        content:
          typeof f.content === 'string'
            ? f.content.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
            : f.content,
      })),
    };
    const res = await apiClient.post<PullRequest>('/gitops/prs', sanitizedPayload);
    return res.data;
  },

  getPR: async (prId: number): Promise<PullRequest> => {
    const res = await apiClient.get<PullRequest>(`/gitops/prs/${prId}`);
    return res.data;
  },

  getPRDiff: async (prId: number): Promise<PRDiffResponse> => {
    const res = await apiClient.get<PRDiffResponse>(`/gitops/prs/${prId}/diff`);
    return res.data;
  },

  reviewPR: async (
    prId: number,
    payload: {
      action: 'approve' | 'reject';
      reviewer: string;
      reviewer_role?: string;
      comment?: string;
    }
  ): Promise<PullRequest> => {
    const res = await apiClient.post<PullRequest>(`/gitops/prs/${prId}/review`, payload);
    return res.data;
  },
};
