export interface BranchInfo {
  name: string;
  commit_sha: string;
  is_protected: boolean;
  commit_message: string;
  commit_date?: string;
}

export interface FileTreeItem {
  path: string;
  type: 'file' | 'dir';
  size?: number;
}

export interface GitCommitInfo {
  sha: string;
  message: string;
  author: string;
  date: string;
}

export interface FileChangeItem {
  path: string;
  content: any; // String or Object
  change_type: 'add' | 'modify' | 'delete';
}

export interface StudioFileChangeItem {
  extension: '.yaml' | '.yml' | '.json';
  content: string | any;
  change_type: 'add' | 'modify' | 'delete';
}

export interface PullRequest {
  id: number;
  title: string;
  description: string;
  source_branch: string;
  target_branch: string;
  author: string;
  role: string;
  status: 'OPEN' | 'APPROVED' | 'MERGED' | 'REJECTED' | 'CLOSED';
  created_at: string;
  updated_at: string;
  reviewed_by?: string;
  reviewed_at?: string;
  review_comment?: string;
  merge_commit_sha?: string;
  files_changed: string[];
}

export interface FileDiffDetail {
  file_path: string;
  change_type: 'added' | 'modified' | 'deleted';
  old_content: string;
  new_content: string;
  diff_patch: string;
}

export interface PRDiffResponse {
  pull_request: PullRequest;
  raw_diff: string;
  changed_files: string[];
  file_diffs?: FileDiffDetail[];
}
