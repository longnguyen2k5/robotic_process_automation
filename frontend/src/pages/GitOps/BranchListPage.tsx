import React, { useState, useEffect } from 'react';
import {
  GitBranch,
  FolderTree,
  FileCode,
  Trash2,
  Lock,
  RefreshCw,
  Info
} from 'lucide-react';
import { gitopsApi } from '../../services/gitops_api';
import { BranchInfo, FileTreeItem } from '../../types/gitops';

export const BranchListPage: React.FC = () => {
  const [branches, setBranches] = useState<BranchInfo[]>([]);
  const [selectedBranch, setSelectedBranch] = useState<string>('main');
  const [fileTree, setFileTree] = useState<FileTreeItem[]>([]);
  const [selectedFilePath, setSelectedFilePath] = useState<string | null>(null);
  const [fileContent, setFileContent] = useState<string | null>(null);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isLoadingTree, setIsLoadingTree] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchBranches = async () => {
    setIsLoading(true);
    try {
      const list = await gitopsApi.listBranches();
      setBranches(list);
      if (!selectedBranch && list.length > 0) {
        setSelectedBranch(list[0].name);
      }
    } catch (err: any) {
      setErrorMessage(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchBranches();
  }, []);

  // Fetch file tree when selected branch changes
  useEffect(() => {
    if (!selectedBranch) return;
    setIsLoadingTree(true);
    setSelectedFilePath(null);
    setFileContent(null);

    gitopsApi.getFileTree(selectedBranch)
      .then((tree) => setFileTree(tree))
      .catch((err) => console.error('Lỗi khi tải file tree:', err))
      .finally(() => setIsLoadingTree(false));
  }, [selectedBranch]);

  // Read file content
  const handleViewFile = async (path: string) => {
    setSelectedFilePath(path);
    try {
      const res = await gitopsApi.getFileContent(selectedBranch, path);
      setFileContent(res.content);
    } catch (err: any) {
      setFileContent(`Lỗi đọc file: ${err.message}`);
    }
  };

  const handleDeleteBranch = async (branchName: string) => {
    if (!confirm(`Bạn có chắc chắn muốn xóa nhánh tạm '${branchName}'?`)) return;
    try {
      await gitopsApi.deleteBranch(branchName, true);
      await fetchBranches();
    } catch (err: any) {
      alert(`Lỗi xóa nhánh: ${err.message}`);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <h1 style={{ fontSize: '1.75rem' }}>GitOps Branches & Files</h1>
          <p style={{ color: 'var(--text-secondary)', marginTop: '4px', fontSize: '0.9rem' }}>
            Duyệt cây thư mục và đọc nội dung Blueprint/Action trực tiếp từ Git Blob.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button className="btn btn-secondary" onClick={fetchBranches} disabled={isLoading}>
            <RefreshCw size={16} className={isLoading ? 'spin' : ''} />
            <span>Làm Mới</span>
          </button>
        </div>
      </div>

      {/* Info notice about transient branch lifecycle */}
      <div style={{
        padding: '12px 18px',
        borderRadius: 'var(--radius-md)',
        background: 'rgba(99, 102, 241, 0.08)',
        border: '1px solid rgba(99, 102, 241, 0.2)',
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        fontSize: '0.85rem',
        color: '#a5b4fc'
      }}>
        <Info size={18} />
        <span>
          Các feature branch được tự động khởi tạo khi bạn tạo Pull Request từ <strong>Step / Action Studio</strong> và sẽ tự động được xóa sau khi Pull Request được duyệt (Approve & Merge) vào nhánh <strong>main</strong>.
        </span>
      </div>

      {/* Main Grid: Branches | File Tree | File Content */}
      <div style={{ display: 'grid', gridTemplateColumns: '300px 320px 1fr', gap: '20px', minHeight: '600px' }}>
        {/* Col 1: Branches */}
        <div className="glass-panel" style={{ padding: '18px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <GitBranch size={16} color="var(--accent-indigo)" />
            <span>Nhánh Git Hiện Tại ({branches.length})</span>
          </h3>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', overflowY: 'auto' }}>
            {branches.map((b) => {
              const isSelected = b.name === selectedBranch;
              return (
                <div
                  key={b.name}
                  onClick={() => setSelectedBranch(b.name)}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 'var(--radius-md)',
                    background: isSelected ? 'rgba(99, 102, 241, 0.2)' : 'rgba(255,255,255,0.02)',
                    border: isSelected ? '1px solid var(--accent-indigo)' : '1px solid var(--border-subtle)',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflow: 'hidden' }}>
                    {b.is_protected ? <Lock size={14} color="#f59e0b" /> : <GitBranch size={14} color="#94a3b8" />}
                    <span style={{ fontSize: '0.85rem', fontWeight: isSelected ? 600 : 500, color: isSelected ? '#ffffff' : 'var(--text-secondary)', textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                      {b.name}
                    </span>
                  </div>

                  {!b.is_protected && (
                    <button
                      className="btn"
                      style={{ padding: '4px', background: 'transparent', color: '#fb7185' }}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteBranch(b.name);
                      }}
                      title="Xóa nhánh thủ công nếu cần dọn dẹp"
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Col 2: File Tree */}
        <div className="glass-panel" style={{ padding: '18px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <h3 style={{ fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FolderTree size={16} color="var(--accent-cyan)" />
            <span>Cây File ({selectedBranch})</span>
          </h3>

          {isLoadingTree ? (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Đang đọc Git tree...</div>
          ) : fileTree.length === 0 ? (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Nhánh rỗng.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', overflowY: 'auto' }}>
              {fileTree.filter(item => item.type === 'file').map((item) => {
                const isSelected = item.path === selectedFilePath;
                return (
                  <div
                    key={item.path}
                    onClick={() => handleViewFile(item.path)}
                    style={{
                      padding: '8px 10px',
                      borderRadius: 'var(--radius-sm)',
                      background: isSelected ? 'rgba(6, 182, 212, 0.15)' : 'transparent',
                      color: isSelected ? '#38bdf8' : 'var(--text-secondary)',
                      cursor: 'pointer',
                      fontSize: '0.8rem',
                      fontFamily: 'var(--font-mono)',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      textOverflow: 'ellipsis',
                      overflow: 'hidden',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    <FileCode size={14} />
                    <span>{item.path}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Col 3: File Content Viewer */}
        <div className="glass-panel" style={{ padding: '18px', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <h3 style={{ fontSize: '0.95rem', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FileCode size={16} color="var(--accent-purple)" />
            <span>{selectedFilePath ? selectedFilePath : 'Nội Dung File'}</span>
          </h3>

          {selectedFilePath ? (
            <pre style={{
              flex: 1,
              padding: '16px',
              borderRadius: 'var(--radius-md)',
              background: '#070a12',
              color: '#f1f5f9',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.825rem',
              overflow: 'auto',
              lineHeight: 1.6
            }}>
              {fileContent || 'Đang tải nội dung...'}
            </pre>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', flex: 1, color: 'var(--text-muted)', fontSize: '0.875rem' }}>
              Chọn một file từ cây bên trái để xem nội dung.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
