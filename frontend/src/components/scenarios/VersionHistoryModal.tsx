import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  History,
  X,
  GitCommit,
  GitPullRequest,
  Clock,
  User,
  AlertCircle,
  CheckCircle2,
  Eye,
  Loader2,
  FileCode
} from 'lucide-react';
import { scenarioApi, CommitHistoryItem } from '../../services/scenario_api';

interface VersionHistoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  filePath: string;
  scenarioId: string;
}

export const VersionHistoryModal: React.FC<VersionHistoryModalProps> = ({
  isOpen,
  onClose,
  filePath,
  scenarioId,
}) => {
  const navigate = useNavigate();

  const [history, setHistory] = useState<CommitHistoryItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [selectedCommit, setSelectedCommit] = useState<CommitHistoryItem | null>(null);
  const [versionContent, setVersionContent] = useState<string>('');
  const [isLoadingContent, setIsLoadingContent] = useState<boolean>(false);

  const [isReverting, setIsReverting] = useState<boolean>(false);
  const [revertAuthor, setRevertAuthor] = useState<string>('Developer');
  const [revertComment, setRevertComment] = useState<string>('');
  const [createdPrInfo, setCreatedPrInfo] = useState<{ id: number; title: string } | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen && filePath) {
      loadHistory();
    } else {
      setHistory([]);
      setSelectedCommit(null);
      setVersionContent('');
      setCreatedPrInfo(null);
      setErrorMessage(null);
    }
  }, [isOpen, filePath]);

  const loadHistory = async () => {
    try {
      setIsLoading(true);
      setErrorMessage(null);
      const data = await scenarioApi.getHistory(filePath);
      setHistory(data);
      if (data.length > 0) {
        handleSelectCommit(data[0]);
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Không thể tải lịch sử commit');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSelectCommit = async (commit: CommitHistoryItem) => {
    setSelectedCommit(commit);
    setCreatedPrInfo(null);
    try {
      setIsLoadingContent(true);
      const res = await scenarioApi.getVersionContent(filePath, commit.sha);
      setVersionContent(res.content);
    } catch (err: any) {
      setVersionContent('// Lỗi đọc nội dung file tại commit này: ' + err.message);
    } finally {
      setIsLoadingContent(false);
    }
  };

  const handleRevert = async () => {
    if (!selectedCommit) return;
    try {
      setIsReverting(true);
      setErrorMessage(null);
      const pr = await scenarioApi.revertViaPR({
        path: filePath,
        commit_sha: selectedCommit.sha,
        author: revertAuthor.trim() || 'Developer',
        comment: revertComment.trim() || undefined,
      });
      setCreatedPrInfo({ id: pr.id, title: pr.title });
    } catch (err: any) {
      setErrorMessage(err.message || 'Không thể tạo PR revert');
    } finally {
      setIsReverting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(15, 23, 42, 0.75)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000,
      padding: '24px'
    }}>
      <div style={{
        background: '#1e293b',
        border: '1px solid #334155',
        borderRadius: '16px',
        width: '100%',
        maxWidth: '1150px',
        height: '85vh',
        display: 'flex',
        flexDirection: 'column',
        boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5)',
        overflow: 'hidden'
      }}>
        {/* Header */}
        <div style={{
          padding: '16px 24px',
          borderBottom: '1px solid #334155',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'rgba(30, 41, 59, 0.8)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{
              width: '36px',
              height: '36px',
              borderRadius: '10px',
              background: 'rgba(99, 102, 241, 0.15)',
              border: '1px solid rgba(99, 102, 241, 0.3)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}>
              <History size={18} color="#818cf8" />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 600, color: '#f8fafc' }}>
                Lịch Sử Phiên Bản (GitOps Version History)
              </h3>
              <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginTop: '2px', fontFamily: 'monospace' }}>
                {filePath}
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              padding: '6px',
              borderRadius: '8px'
            }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Content Body */}
        <div style={{ display: 'flex', flex: 1, minHeight: 0 }}>
          {/* Left: Commit List */}
          <div style={{
            width: '360px',
            borderRight: '1px solid #334155',
            overflowY: 'auto',
            background: 'rgba(15, 23, 42, 0.4)',
            padding: '12px'
          }}>
            <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#64748b', textTransform: 'uppercase', marginBottom: '8px', padding: '0 8px' }}>
              Danh sách commits ({history.length})
            </div>

            {isLoading ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '40px', color: '#94a3b8', gap: '8px' }}>
                <Loader2 size={18} className="animate-spin" /> Đang tải lịch sử...
              </div>
            ) : history.length === 0 ? (
              <div style={{ padding: '24px', textAlign: 'center', color: '#64748b', fontSize: '0.85rem' }}>
                Chưa có lịch sử commit nào cho file này.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                {history.map((commit, idx) => {
                  const isSelected = selectedCommit?.sha === commit.sha;
                  return (
                    <div
                      key={commit.sha}
                      onClick={() => handleSelectCommit(commit)}
                      style={{
                        padding: '12px',
                        borderRadius: '10px',
                        background: isSelected ? 'rgba(99, 102, 241, 0.15)' : 'rgba(30, 41, 59, 0.5)',
                        border: isSelected ? '1px solid #6366f1' : '1px solid transparent',
                        cursor: 'pointer',
                        transition: 'all 0.15s ease'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                        <span style={{
                          fontFamily: 'monospace',
                          fontSize: '0.75rem',
                          background: isSelected ? '#4f46e5' : '#334155',
                          color: '#ffffff',
                          padding: '2px 6px',
                          borderRadius: '4px'
                        }}>
                          {commit.short_sha}
                        </span>
                        {idx === 0 && (
                          <span style={{ fontSize: '0.65rem', background: '#065f46', color: '#34d399', padding: '2px 6px', borderRadius: '4px', fontWeight: 600 }}>
                            Hiện tại
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize: '0.85rem', color: '#f1f5f9', fontWeight: 500, marginBottom: '6px', lineHeight: '1.3', wordBreak: 'break-word' }}>
                        {commit.message}
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '0.75rem', color: '#94a3b8' }}>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                          <User size={12} /> {commit.author}
                        </span>
                        {commit.date && (
                          <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                            <Clock size={12} /> {new Date(commit.date).toLocaleDateString('vi-VN')}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Right: Version Preview & Revert Action */}
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
            {selectedCommit ? (
              <>
                {/* Commit info bar */}
                <div style={{
                  padding: '12px 20px',
                  background: 'rgba(30, 41, 59, 0.6)',
                  borderBottom: '1px solid #334155',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center'
                }}>
                  <div>
                    <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>Nội dung tại commit: </span>
                    <span style={{ fontFamily: 'monospace', fontWeight: 600, color: '#a5b4fc' }}>
                      {selectedCommit.short_sha}
                    </span>
                    <span style={{ color: '#cbd5e1', fontSize: '0.85rem', marginLeft: '8px' }}>
                      — "{selectedCommit.message}"
                    </span>
                  </div>
                </div>

                {/* Code Preview */}
                <div style={{
                  flex: 1,
                  minHeight: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  padding: '16px',
                  boxSizing: 'border-box'
                }}>
                  {isLoadingContent ? (
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#94a3b8', gap: '8px' }}>
                      <Loader2 size={20} className="animate-spin" /> Đang tải nội dung commit...
                    </div>
                  ) : (
                    <pre style={{
                      margin: 0,
                      flex: 1,
                      minHeight: 0,
                      fontFamily: 'Fira Code, Consolas, Monaco, monospace',
                      fontSize: '0.84rem',
                      lineHeight: '1.55',
                      color: '#e2e8f0',
                      background: '#0b1120',
                      padding: '16px',
                      borderRadius: '8px',
                      border: '1px solid #334155',
                      overflow: 'auto',
                      whiteSpace: 'pre',
                      boxSizing: 'border-box'
                    }}>
                      {versionContent}
                    </pre>
                  )}
                </div>

                {/* PR Result Banner */}
                {createdPrInfo && (
                  <div style={{
                    margin: '12px 20px',
                    padding: '12px 16px',
                    background: 'rgba(16, 185, 129, 0.1)',
                    border: '1px solid rgba(16, 185, 129, 0.3)',
                    borderRadius: '8px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#34d399', fontSize: '0.85rem' }}>
                      <CheckCircle2 size={18} />
                      <span>
                        Đã tạo Pull Request <strong>#{createdPrInfo.id}</strong> ({createdPrInfo.title}) thành công!
                      </span>
                    </div>
                    <button
                      onClick={() => {
                        onClose();
                        navigate(`/gitops/prs/${createdPrInfo.id}`);
                      }}
                      style={{
                        padding: '6px 12px',
                        borderRadius: '6px',
                        background: '#10b981',
                        color: '#ffffff',
                        border: 'none',
                        cursor: 'pointer',
                        fontSize: '0.8rem',
                        fontWeight: 600
                      }}
                    >
                      Xem Pull Request &rarr;
                    </button>
                  </div>
                )}

                {/* Error Banner */}
                {errorMessage && (
                  <div style={{
                    margin: '12px 20px',
                    padding: '10px 16px',
                    background: 'rgba(239, 68, 68, 0.1)',
                    border: '1px solid rgba(239, 68, 68, 0.3)',
                    borderRadius: '8px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    color: '#f87171',
                    fontSize: '0.85rem'
                  }}>
                    <AlertCircle size={16} />
                    <span>{errorMessage}</span>
                  </div>
                )}

                {/* Footer / Revert Action Bar */}
                <div style={{
                  padding: '16px 20px',
                  background: 'rgba(30, 41, 59, 0.8)',
                  borderTop: '1px solid #334155',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '16px'
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flex: 1 }}>
                    <input
                      type="text"
                      placeholder="Tên người yêu cầu revert"
                      value={revertAuthor}
                      onChange={(e) => setRevertAuthor(e.target.value)}
                      style={{
                        padding: '6px 10px',
                        borderRadius: '6px',
                        border: '1px solid #475569',
                        background: '#0f172a',
                        color: '#f8fafc',
                        fontSize: '0.8rem',
                        width: '180px'
                      }}
                    />
                    <input
                      type="text"
                      placeholder="Lý do revert (tùy chọn)..."
                      value={revertComment}
                      onChange={(e) => setRevertComment(e.target.value)}
                      style={{
                        padding: '6px 10px',
                        borderRadius: '6px',
                        border: '1px solid #475569',
                        background: '#0f172a',
                        color: '#f8fafc',
                        fontSize: '0.8rem',
                        flex: 1
                      }}
                    />
                  </div>

                  <button
                    onClick={handleRevert}
                    disabled={isReverting || !selectedCommit}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      padding: '8px 16px',
                      borderRadius: '8px',
                      background: 'linear-gradient(135deg, #6366f1 0%, #4f46e5 100%)',
                      color: '#ffffff',
                      border: 'none',
                      cursor: isReverting ? 'not-allowed' : 'pointer',
                      fontWeight: 600,
                      fontSize: '0.85rem',
                      opacity: isReverting ? 0.7 : 1,
                      boxShadow: '0 4px 12px rgba(99, 102, 241, 0.3)'
                    }}
                  >
                    {isReverting ? (
                      <>
                        <Loader2 size={16} className="animate-spin" /> Đang tạo PR revert...
                      </>
                    ) : (
                      <>
                        <GitPullRequest size={16} /> Revert về bản này (Tạo PR)
                      </>
                    )}
                  </button>
                </div>
              </>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#64748b' }}>
                Chọn một commit bên trái để xem nội dung
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
