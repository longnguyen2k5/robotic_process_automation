import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  GitPullRequest,
  CheckCircle2,
  XCircle,
  FileCode,
  GitMerge,
  ShieldCheck,
  UserCheck,
  Clock,
  Columns,
  Rows,
  FilePlus2,
  FileMinus2,
  FileEdit,
  Code2,
  Maximize2,
  Minimize2,
  Sparkles,
} from 'lucide-react';
import { DiffEditor, Editor } from '@monaco-editor/react';
import { gitopsApi } from '../../services/gitops_api';
import { FileDiffDetail, PRDiffResponse, PullRequest } from '../../types/gitops';
import { StatusBadge } from '../../components/common/Badge';

export const PullRequestDetailPage: React.FC = () => {
  const { prId } = useParams<{ prId: string }>();
  const navigate = useNavigate();

  const [diffData, setDiffData] = useState<PRDiffResponse | null>(null);
  const [selectedFileIdx, setSelectedFileIdx] = useState<number>(0);
  const [diffViewMode, setDiffViewMode] = useState<'split' | 'inline' | 'old' | 'new' | 'raw'>('split');
  const [isFullWidth, setIsFullWidth] = useState<boolean>(false);

  const [reviewerName, setReviewerName] = useState<string>('Lead Reviewer');
  const [reviewerRole, setReviewerRole] = useState<string>('lead_reviewer');
  const [reviewComment, setReviewComment] = useState<string>(
    'Đã kiểm tra logic step/action và chấp thuận merge vào main.'
  );

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchPR = async () => {
    if (!prId) return;
    setIsLoading(true);
    try {
      const data = await gitopsApi.getPRDiff(parseInt(prId, 10));
      setDiffData(data);
      setSelectedFileIdx(0);
    } catch (err: any) {
      setErrorMessage(err.message || 'Không thể tải thông tin PR.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchPR();
  }, [prId]);

  const handleReview = async (action: 'approve' | 'reject') => {
    if (!prId) return;
    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      await gitopsApi.reviewPR(parseInt(prId, 10), {
        action,
        reviewer: reviewerName,
        reviewer_role: reviewerRole,
        comment: reviewComment,
      });

      await fetchPR();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi review PR.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const getFileLanguage = (filePath: string): string => {
    if (filePath.endsWith('.yaml') || filePath.endsWith('.yml')) return 'yaml';
    if (filePath.endsWith('.json')) return 'json';
    if (filePath.endsWith('.py')) return 'python';
    if (filePath.endsWith('.ts') || filePath.endsWith('.tsx')) return 'typescript';
    if (filePath.endsWith('.js') || filePath.endsWith('.jsx')) return 'javascript';
    return 'yaml';
  };

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '400px', color: 'var(--text-secondary)' }}>
        <span className="dot-pulse" style={{ color: 'var(--accent-indigo)' }}></span>
        <span style={{ marginLeft: '12px' }}>Đang tải chi tiết Pull Request & Git Diff...</span>
      </div>
    );
  }

  if (!diffData) {
    return (
      <div className="glass-panel" style={{ padding: '40px', textAlign: 'center', color: '#fb7185' }}>
        {errorMessage || 'Không tìm thấy PR.'}
      </div>
    );
  }

  const { pull_request: pr, raw_diff, changed_files, file_diffs = [] } = diffData;
  const isOpen = pr.status === 'OPEN';

  // Selected file diff
  const currentFileDiff: FileDiffDetail | undefined = file_diffs[selectedFileIdx] || (
    changed_files[selectedFileIdx]
      ? {
          file_path: changed_files[selectedFileIdx],
          change_type: 'modified',
          old_content: '',
          new_content: '',
          diff_patch: raw_diff,
        }
      : undefined
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Back button & Action Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <button className="btn btn-secondary" onClick={() => navigate('/gitops/prs')}>
          <ArrowLeft size={16} /> Danh Sách Pull Requests
        </button>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setIsFullWidth(!isFullWidth)}
            style={{ fontSize: '0.8rem', padding: '6px 12px', display: 'flex', alignItems: 'center', gap: '6px' }}
          >
            {isFullWidth ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
            <span>{isFullWidth ? 'Thu gọn khung Diff' : 'Mở rộng toàn màn hình'}</span>
          </button>
        </div>
      </div>

      {/* PR Header Card */}
      <div className="glass-panel" style={{ padding: '20px 24px' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <StatusBadge status={pr.status} />
              <h1 style={{ fontSize: '1.35rem', margin: 0 }}>Pull Request #{pr.id}: {pr.title}</h1>
            </div>
            {pr.description && (
              <p style={{ color: 'var(--text-secondary)', marginTop: '8px', fontSize: '0.875rem' }}>
                {pr.description}
              </p>
            )}
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginTop: '10px', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              <div>Nhánh: <strong style={{ color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>{pr.source_branch} &rarr; {pr.target_branch}</strong></div>
              <div>Tác giả: <strong style={{ color: 'var(--text-primary)' }}>{pr.author} ({pr.role})</strong></div>
              <div>Ngày tạo: <strong>{new Date(pr.created_at).toLocaleString('vi-VN')}</strong></div>
            </div>
          </div>
        </div>

        {/* Review Outcome info if not OPEN */}
        {!isOpen && pr.reviewed_by && (
          <div style={{
            marginTop: '16px',
            padding: '12px 16px',
            borderRadius: 'var(--radius-md)',
            background: pr.status === 'MERGED' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(244, 63, 94, 0.12)',
            border: `1px solid ${pr.status === 'MERGED' ? 'rgba(16, 185, 129, 0.3)' : 'rgba(244, 63, 94, 0.3)'}`,
            fontSize: '0.85rem'
          }}>
            <div style={{ fontWeight: 600, color: pr.status === 'MERGED' ? '#34d399' : '#fb7185' }}>
              {pr.status === 'MERGED' ? '✅ Đã được Approve & Merge vào nhánh main' : '❌ Đã bị Từ chối (Rejected)'}
            </div>
            <div style={{ fontSize: '0.78rem', marginTop: '4px', color: 'var(--text-secondary)' }}>
              Bởi <strong>{pr.reviewed_by}</strong> lúc {pr.reviewed_at ? new Date(pr.reviewed_at).toLocaleString('vi-VN') : ''}
              {pr.merge_commit_sha && (
                <span> (Merge SHA: <code style={{ fontFamily: 'var(--font-mono)' }}>{pr.merge_commit_sha.slice(0, 7)}</code>)</span>
              )}
            </div>
            {pr.review_comment && (
              <div style={{ marginTop: '6px', fontSize: '0.82rem', fontStyle: 'italic', color: 'var(--text-primary)' }}>
                "{pr.review_comment}"
              </div>
            )}
          </div>
        )}
      </div>

      {/* Main Diff Area + Review Sidebar */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: isFullWidth ? '1fr' : '1fr 340px',
        gap: '20px',
        alignItems: 'start',
      }}>
        {/* Left / Main: Visual Diff Viewer */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', minWidth: 0 }}>
          {/* File Selector Tabs */}
          <div className="glass-panel" style={{ padding: '14px 18px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.9rem', fontWeight: 700, color: '#f1f5f9' }}>
                <FileCode size={16} color="var(--accent-cyan)" />
                <span>Danh Sách File Thay Đổi Trong PR ({file_diffs.length || changed_files.length})</span>
              </div>
              <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                Chọn file bên dưới để xem so sánh chi tiết giữa bản <strong>OLD (main)</strong> và <strong>NEW (PR)</strong>
              </span>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
              {(file_diffs.length > 0 ? file_diffs : changed_files.map((f) => ({ file_path: f, change_type: 'modified' as const }))).map((item: any, idx) => {
                const isSelected = idx === selectedFileIdx;
                const pathParts = item.file_path.split('/');
                const fileName = pathParts.pop();
                const dirPath = pathParts.join('/');

                const badgeBg =
                  item.change_type === 'added'
                    ? 'rgba(16, 185, 129, 0.18)'
                    : item.change_type === 'deleted'
                    ? 'rgba(244, 63, 94, 0.18)'
                    : 'rgba(56, 189, 248, 0.18)';
                const badgeColor =
                  item.change_type === 'added'
                    ? '#34d399'
                    : item.change_type === 'deleted'
                    ? '#fb7185'
                    : '#38bdf8';
                const badgeLabel =
                  item.change_type === 'added'
                    ? '+ ADD'
                    : item.change_type === 'deleted'
                    ? '- DEL'
                    : '~ MOD';

                return (
                  <button
                    key={item.file_path}
                    type="button"
                    onClick={() => setSelectedFileIdx(idx)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      padding: '6px 12px',
                      borderRadius: '6px',
                      fontSize: '0.8rem',
                      fontFamily: 'var(--font-mono)',
                      cursor: 'pointer',
                      border: isSelected ? '1px solid #38bdf8' : '1px solid #334155',
                      background: isSelected ? 'rgba(56, 189, 248, 0.12)' : 'rgba(15, 23, 42, 0.6)',
                      color: isSelected ? '#f8fafc' : '#94a3b8',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    <span
                      style={{
                        padding: '1px 5px',
                        borderRadius: '3px',
                        fontSize: '0.68rem',
                        fontWeight: 700,
                        background: badgeBg,
                        color: badgeColor,
                      }}
                    >
                      {badgeLabel}
                    </span>
                    <span>
                      {dirPath && <span style={{ opacity: 0.5 }}>{dirPath}/</span>}
                      <strong>{fileName}</strong>
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Diff Viewer Card */}
          {currentFileDiff ? (
            <div className="glass-panel" style={{ padding: '0', overflow: 'hidden', border: '1px solid var(--border-subtle)' }}>
              {/* Toolbar */}
              <div
                style={{
                  padding: '10px 16px',
                  background: 'rgba(255, 255, 255, 0.03)',
                  borderBottom: '1px solid var(--border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: '10px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <FileCode size={16} color="#38bdf8" />
                  <span style={{ fontSize: '0.85rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f8fafc' }}>
                    {currentFileDiff.file_path}
                  </span>
                  <span
                    style={{
                      fontSize: '0.72rem',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      fontWeight: 600,
                      background:
                        currentFileDiff.change_type === 'added'
                          ? 'rgba(16, 185, 129, 0.15)'
                          : currentFileDiff.change_type === 'deleted'
                          ? 'rgba(244, 63, 94, 0.15)'
                          : 'rgba(56, 189, 248, 0.15)',
                      color:
                        currentFileDiff.change_type === 'added'
                          ? '#34d399'
                          : currentFileDiff.change_type === 'deleted'
                          ? '#fb7185'
                          : '#38bdf8',
                    }}
                  >
                    {currentFileDiff.change_type === 'added'
                      ? 'File mới tạo'
                      : currentFileDiff.change_type === 'deleted'
                      ? 'File đã bị xóa'
                      : 'File được chỉnh sửa'}
                  </span>
                </div>

                {/* View Mode Buttons */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <button
                    type="button"
                    onClick={() => setDiffViewMode('split')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '5px',
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: diffViewMode === 'split' ? '1px solid #38bdf8' : '1px solid #334155',
                      background: diffViewMode === 'split' ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                      color: diffViewMode === 'split' ? '#38bdf8' : '#94a3b8',
                    }}
                    title="So sánh 2 cột song song (Trái: OLD - Phải: NEW)"
                  >
                    <Columns size={13} />
                    <span>Side-by-Side (2 Cột)</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setDiffViewMode('inline')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '5px',
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: diffViewMode === 'inline' ? '1px solid #818cf8' : '1px solid #334155',
                      background: diffViewMode === 'inline' ? 'rgba(129, 140, 248, 0.15)' : 'transparent',
                      color: diffViewMode === 'inline' ? '#818cf8' : '#94a3b8',
                    }}
                    title="So sánh gộp 1 cột dòng cũ/dòng mới"
                  >
                    <Rows size={13} />
                    <span>Inline Diff</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setDiffViewMode('old')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: diffViewMode === 'old' ? '1px solid #fb7185' : '1px solid #334155',
                      background: diffViewMode === 'old' ? 'rgba(244, 63, 94, 0.15)' : 'transparent',
                      color: diffViewMode === 'old' ? '#fb7185' : '#94a3b8',
                    }}
                    title="Xem toàn bộ file trên nhánh main"
                  >
                    <span>🔴 Bản OLD (main)</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setDiffViewMode('new')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: diffViewMode === 'new' ? '1px solid #34d399' : '1px solid #334155',
                      background: diffViewMode === 'new' ? 'rgba(16, 185, 129, 0.15)' : 'transparent',
                      color: diffViewMode === 'new' ? '#34d399' : '#94a3b8',
                    }}
                    title="Xem toàn bộ file trên nhánh PR"
                  >
                    <span>🟢 Bản NEW (PR)</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setDiffViewMode('raw')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: diffViewMode === 'raw' ? '1px solid #f59e0b' : '1px solid #334155',
                      background: diffViewMode === 'raw' ? 'rgba(245, 158, 11, 0.15)' : 'transparent',
                      color: diffViewMode === 'raw' ? '#fbbf24' : '#94a3b8',
                    }}
                    title="Xem raw git diff patch"
                  >
                    <Code2 size={13} />
                    <span>Raw Patch</span>
                  </button>
                </div>
              </div>

              {/* Visual Labels Header for Side-by-Side Mode */}
              {diffViewMode === 'split' && (
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '1fr 1fr',
                    background: '#090d16',
                    borderBottom: '1px solid #1e293b',
                    fontSize: '0.78rem',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 600,
                  }}
                >
                  <div
                    style={{
                      padding: '8px 16px',
                      borderRight: '1px solid #1e293b',
                      color: '#fb7185',
                      background: 'rgba(244, 63, 94, 0.06)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <FileMinus2 size={14} />
                      <span>OLD: Bản gốc trên nhánh {pr.target_branch} (main)</span>
                    </div>
                    <span style={{ fontSize: '0.7rem', color: '#94a3b8' }}>Dòng đỏ = Bị xóa / Bị sửa</span>
                  </div>

                  <div
                    style={{
                      padding: '8px 16px',
                      color: '#34d399',
                      background: 'rgba(16, 185, 129, 0.06)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <FilePlus2 size={14} />
                      <span>NEW: Bản mới từ nhánh {pr.source_branch}</span>
                    </div>
                    <span style={{ fontSize: '0.7rem', color: '#94a3b8' }}>Dòng xanh = Được thêm / Cập nhật</span>
                  </div>
                </div>
              )}

              {/* Informational banner for Add / Delete */}
              {currentFileDiff.change_type === 'added' && diffViewMode !== 'raw' && (
                <div style={{ padding: '8px 16px', background: 'rgba(16, 185, 129, 0.1)', color: '#34d399', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Sparkles size={14} />
                  <span>File này là file <strong>TẠO MỚI HOÀN TOÀN</strong> trong Pull Request này. Cột NEW thể hiện toàn bộ nội dung file mới.</span>
                </div>
              )}
              {currentFileDiff.change_type === 'deleted' && diffViewMode !== 'raw' && (
                <div style={{ padding: '8px 16px', background: 'rgba(244, 63, 94, 0.1)', color: '#fb7185', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <FileMinus2 size={14} />
                  <span>File này bị <strong>XÓA</strong> trong Pull Request này. Cột OLD thể hiện nội dung file trước khi xóa trên main.</span>
                </div>
              )}

              {/* Editor Component View */}
              {(diffViewMode === 'split' || diffViewMode === 'inline') && (
                <div style={{ height: '580px', width: '100%' }}>
                  <DiffEditor
                    height="100%"
                    width="100%"
                    language={getFileLanguage(currentFileDiff.file_path)}
                    original={currentFileDiff.old_content || ''}
                    modified={currentFileDiff.new_content || ''}
                    theme="vs-dark"
                    options={{
                      readOnly: true,
                      renderSideBySide: diffViewMode === 'split',
                      minimap: { enabled: false },
                      fontSize: 13,
                      fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                      scrollBeyondLastLine: false,
                      diffWordWrap: 'on',
                      lineNumbers: 'on',
                      automaticLayout: true,
                    }}
                  />
                </div>
              )}

              {diffViewMode === 'old' && (
                <div style={{ height: '580px', width: '100%' }}>
                  <Editor
                    height="100%"
                    width="100%"
                    language={getFileLanguage(currentFileDiff.file_path)}
                    value={currentFileDiff.old_content || '// (File không tồn tại trên nhánh main)'}
                    theme="vs-dark"
                    options={{
                      readOnly: true,
                      minimap: { enabled: false },
                      fontSize: 13,
                      fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                      scrollBeyondLastLine: false,
                      wordWrap: 'on',
                      lineNumbers: 'on',
                    }}
                  />
                </div>
              )}

              {diffViewMode === 'new' && (
                <div style={{ height: '580px', width: '100%' }}>
                  <Editor
                    height="100%"
                    width="100%"
                    language={getFileLanguage(currentFileDiff.file_path)}
                    value={currentFileDiff.new_content || '// (File đã bị xóa trong PR này)'}
                    theme="vs-dark"
                    options={{
                      readOnly: true,
                      minimap: { enabled: false },
                      fontSize: 13,
                      fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                      scrollBeyondLastLine: false,
                      wordWrap: 'on',
                      lineNumbers: 'on',
                    }}
                  />
                </div>
              )}

              {diffViewMode === 'raw' && (
                <pre
                  style={{
                    padding: '16px',
                    margin: 0,
                    background: '#070a12',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.8rem',
                    overflowX: 'auto',
                    lineHeight: 1.5,
                    maxHeight: '580px',
                  }}
                >
                  {(currentFileDiff.diff_patch || raw_diff) ? (
                    (currentFileDiff.diff_patch || raw_diff).split('\n').map((line, idx) => {
                      let color = '#94a3b8';
                      let bg = 'transparent';
                      if (line.startsWith('+') && !line.startsWith('+++')) {
                        color = '#34d399';
                        bg = 'rgba(16, 185, 129, 0.1)';
                      } else if (line.startsWith('-') && !line.startsWith('---')) {
                        color = '#fb7185';
                        bg = 'rgba(244, 63, 94, 0.1)';
                      } else if (line.startsWith('@@')) {
                        color = '#818cf8';
                      }
                      return (
                        <div key={idx} style={{ color, background: bg, padding: '1px 4px' }}>
                          {line || ' '}
                        </div>
                      );
                    })
                  ) : (
                    <div style={{ color: 'var(--text-muted)' }}>Không có nội dung diff thay đổi cho file này.</div>
                  )}
                </pre>
              )}
            </div>
          ) : (
            <div className="glass-panel" style={{ padding: '30px', textAlign: 'center', color: '#94a3b8' }}>
              Chưa chọn file để xem so sánh Git Diff.
            </div>
          )}
        </div>

        {/* Right Sidebar: RBAC Review Box */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div className="glass-panel" style={{ padding: '24px', border: '1px solid rgba(129, 140, 248, 0.25)' }}>
            <h3 style={{ fontSize: '1.05rem', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldCheck size={18} color="var(--accent-indigo)" />
              <span>RBAC Review & Merge</span>
            </h3>

            {isOpen ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label">Tên Người Duyệt (Reviewer)</label>
                  <input
                    type="text"
                    className="input-control"
                    value={reviewerName}
                    onChange={(e) => setReviewerName(e.target.value)}
                  />
                </div>

                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label">Vai Trò (Reviewer Role)</label>
                  <select
                    className="input-control"
                    value={reviewerRole}
                    onChange={(e) => setReviewerRole(e.target.value)}
                  >
                    <option value="lead_reviewer">Lead Reviewer (Cho phép Merge)</option>
                    <option value="admin">Admin (Cho phép Merge)</option>
                    <option value="developer">Developer (Chỉ xem xét)</option>
                  </select>
                  <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Chỉ <strong>lead_reviewer</strong> hoặc <strong>admin</strong> mới đủ quyền merge vào main.
                  </span>
                </div>

                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label">Nhận Xét (Comment)</label>
                  <textarea
                    className="input-control"
                    rows={3}
                    value={reviewComment}
                    onChange={(e) => setReviewComment(e.target.value)}
                  />
                </div>

                {errorMessage && (
                  <div style={{
                    padding: '10px 14px',
                    borderRadius: 'var(--radius-md)',
                    background: 'rgba(244, 63, 94, 0.15)',
                    border: '1px solid rgba(244, 63, 94, 0.3)',
                    color: '#fb7185',
                    fontSize: '0.8rem'
                  }}>
                    {errorMessage}
                  </div>
                )}

                <div style={{ display: 'flex', gap: '10px', marginTop: '10px' }}>
                  <button
                    className="btn btn-danger"
                    style={{ flex: 1 }}
                    onClick={() => handleReview('reject')}
                    disabled={isSubmitting}
                  >
                    <XCircle size={16} /> Từ Chối
                  </button>

                  <button
                    className="btn btn-success"
                    style={{ flex: 1 }}
                    onClick={() => handleReview('approve')}
                    disabled={isSubmitting}
                  >
                    <CheckCircle2 size={16} /> Approve & Merge
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
                Pull Request này đã được xử lý (trạng thái: <strong>{pr.status}</strong>) và không thể review lại.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
