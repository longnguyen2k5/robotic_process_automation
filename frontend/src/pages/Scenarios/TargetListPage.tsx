import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Target,
  Search,
  Plus,
  RefreshCw,
  Globe,
  Monitor,
  Code2,
  Trash2,
  History,
  ShieldAlert,
  ChevronDown,
  ChevronUp,
  Check,
  Copy,
  Layers,
  X,
  CheckCircle2,
  AlertTriangle,
  GitPullRequest,
  Edit3,
} from 'lucide-react';
import Editor from '@monaco-editor/react';
import { scenarioApi, InventoryItem } from '../../services/scenario_api';
import { compilerApi } from '../../services/compiler_api';
import { gitopsApi } from '../../services/gitops_api';
import { VersionHistoryModal } from '../../components/scenarios/VersionHistoryModal';
import { DomainFilterDropdown } from '../../components/scenarios/DomainFilterDropdown';

export const TargetListPage: React.FC = () => {
  const navigate = useNavigate();

  const [targets, setTargets] = useState<InventoryItem[]>([]);
  const [domains, setDomains] = useState<string[]>([]);
  const [selectedDomain, setSelectedDomain] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Expanded callers accordion per item
  const [expandedCallersId, setExpandedCallersId] = useState<string | null>(null);

  // Version history modal state
  const [historyTarget, setHistoryTarget] = useState<{ path: string; id: string } | null>(null);

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<InventoryItem | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // Editor Modal State (Sửa / Tạo qua PR)
  const [editorModalOpen, setEditorModalOpen] = useState<boolean>(false);
  const [editingPath, setEditingPath] = useState<string>('');
  const [editorContent, setEditorContent] = useState<string>('');
  const [initialContent, setInitialContent] = useState<string>('');
  const [isCreatingNew, setIsCreatingNew] = useState<boolean>(false);

  // PR Form
  const [prTitle, setPrTitle] = useState<string>('');
  const [prDescription, setPrDescription] = useState<string>('');
  const [prAuthor, setPrAuthor] = useState<string>('Automation Engineer');
  const [isSavingPR, setIsSavingPR] = useState<boolean>(false);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState<string | null>(null);
  const [saveErrorMsg, setSaveErrorMsg] = useState<string | null>(null);

  // Syntax Validation State
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [validationResult, setValidationResult] = useState<{
    is_valid: boolean;
    schema_type?: string;
    message?: string;
    errors?: string[];
    warnings?: string[];
  } | null>(null);

  useEffect(() => {
    loadData();
  }, [selectedDomain]);

  const loadData = async () => {
    try {
      setIsLoading(true);
      const [doms, allInventory] = await Promise.all([
        scenarioApi.getDomains(),
        scenarioApi.getTargets(selectedDomain),
      ]);
      setDomains(['ALL', ...doms]);
      setTargets(allInventory);
    } catch (err: any) {
      console.error('Lỗi tải danh sách Targets:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const filteredTargets = targets.filter((t) => {
    const q = searchQuery.toLowerCase();
    return (
      t.item_id.toLowerCase().includes(q) ||
      (t.name && t.name.toLowerCase().includes(q)) ||
      (t.summary && t.summary.toLowerCase().includes(q)) ||
      (t.description && t.description.toLowerCase().includes(q)) ||
      t.domain.toLowerCase().includes(q)
    );
  });

  const handleCopyId = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleValidateSyntax = async () => {
    try {
      setIsValidating(true);
      setValidationResult(null);
      const res = await compilerApi.validateTarget(editorContent);
      setValidationResult(res);
    } catch (err: any) {
      setValidationResult({
        is_valid: false,
        schema_type: 'Target',
        message: err.message || 'Lỗi kiểm tra cú pháp Target',
        errors: [err.message],
        warnings: [],
      });
    } finally {
      setIsValidating(false);
    }
  };

  const hasChanges = isCreatingNew
    ? editorContent.trim().length > 0
    : editorContent.trim() !== initialContent.trim();

  const handleSavePR = async () => {
    if (!hasChanges) {
      alert('Không có thay đổi nào trong mã nguồn để tạo commit hoặc Pull Request.');
      return;
    }
    if (!prTitle.trim()) {
      alert('Vui lòng nhập tiêu đề Pull Request');
      return;
    }
    try {
      setIsSavingPR(true);
      setSaveErrorMsg(null);
      setSaveSuccessMsg(null);

      const res = await gitopsApi.createPR({
        title: prTitle.trim(),
        description: prDescription.trim(),
        author: prAuthor.trim() || 'Automation Engineer',
        files: [
          {
            extension: '.yaml',
            content: editorContent,
            change_type: isCreatingNew ? 'add' : 'modify',
          },
        ],
      });

      setSaveSuccessMsg(`Đã tạo PR #${res.id} thành công: "${res.title}". Đang chuyển hướng...`);
      setTimeout(() => {
        setEditorModalOpen(false);
        navigate(`/gitops/prs/${res.id}`);
      }, 1500);
    } catch (err: any) {
      setSaveErrorMsg(err.response?.data?.detail || err.message || 'Lỗi khi tạo Pull Request');
    } finally {
      setIsSavingPR(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      setIsDeleting(true);
      setDeleteError(null);
      await scenarioApi.deleteScenario(deleteTarget.path);
      setDeleteTarget(null);
      await loadData();
    } catch (err: any) {
      setDeleteError(err.response?.data?.detail || err.message || 'Lỗi khi xóa Target');
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Page Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '1.75rem' }}>Targets</h1>
            <span
              style={{
                fontSize: '0.75rem',
                fontWeight: 700,
                padding: '3px 10px',
                borderRadius: '12px',
                background: 'rgba(99, 102, 241, 0.15)',
                color: '#a5b4fc',
                border: '1px solid rgba(99, 102, 241, 0.3)',
              }}
            >
              {targets.length} targets
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={loadData}
            title="Tải lại danh sách"
            style={{ padding: '8px 12px' }}
          >
            <RefreshCw size={16} className={isLoading ? 'animate-spin' : ''} />
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() =>
              navigate(
                selectedDomain !== 'ALL'
                  ? `/studio/target?domain=${encodeURIComponent(selectedDomain)}`
                  : '/studio/target'
              )
            }
            style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 18px' }}
          >
            <Plus size={18} />
            <span>Tạo Target Mới (Studio)</span>
          </button>
        </div>
      </div>

      {/* Filter & Search Toolbar */}
      <div
        className="glass-panel"
        style={{
          position: 'relative',
          zIndex: 30,
          padding: '16px 20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '16px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px', flex: 1 }}>
          {/* Search Box */}
          <div style={{ position: 'relative', width: '320px' }}>
            <Search
              size={16}
              style={{
                position: 'absolute',
                left: '12px',
                top: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--text-muted)',
              }}
            />
            <input
              type="text"
              className="input-control"
              placeholder="Tìm theo Target ID, selector, tên..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ paddingLeft: '36px', height: '38px', fontSize: '0.875rem' }}
            />
          </div>

          {/* Domain Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <DomainFilterDropdown
              domains={domains}
              selectedDomain={selectedDomain}
              onSelectDomain={(dom) => setSelectedDomain(dom)}
            />
          </div>

          {searchQuery && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setSearchQuery('')}
              style={{ padding: '6px 12px', fontSize: '0.8rem' }}
            >
              Xóa tìm kiếm
            </button>
          )}
        </div>
      </div>

      {/* Table Panel */}
      <div className="glass-panel" style={{ position: 'relative', zIndex: 1, overflow: 'hidden' }}>
        <table style={{ width: '100%', tableLayout: 'fixed', borderCollapse: 'collapse', textAlign: 'left' }}>
          <colgroup>
            <col style={{ width: '40%' }} />
            <col style={{ width: '13%' }} />
            <col style={{ width: '12%' }} />
            <col style={{ width: '15%' }} />
            <col style={{ width: '20%' }} />
          </colgroup>
          <thead>
            <tr
              style={{
                borderBottom: '1px solid var(--border-subtle)',
                background: 'rgba(255, 255, 255, 0.02)',
                color: 'var(--text-muted)',
                fontSize: '0.72rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
              }}
            >
              <th style={{ padding: '12px 16px' }}>Mã Target / Selector</th>
              <th style={{ padding: '12px 16px' }}>Loại (Type)</th>
              <th style={{ padding: '12px 16px' }}>Phân Vùng (Domain)</th>
              <th style={{ padding: '12px 16px' }}>Sử Dụng (Callers)</th>
              <th style={{ padding: '12px 16px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Đang tải danh sách Targets...
                </td>
              </tr>
            ) : filteredTargets.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Không tìm thấy Target nào phù hợp với điều kiện tìm kiếm.
                </td>
              </tr>
            ) : (
              filteredTargets.map((item) => {
                const isWeb = item.type === 'TARGET_WEB';
                const isCallersExpanded = expandedCallersId === item.item_id;

                return (
                  <React.Fragment key={item.item_id}>
                    <tr
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        background: isCallersExpanded ? 'rgba(99, 102, 241, 0.05)' : 'transparent',
                        cursor: 'pointer',
                        transition: 'background 0.15s ease',
                      }}
                      onClick={() => setExpandedCallersId(isCallersExpanded ? null : item.item_id)}
                      onMouseEnter={(e) => {
                        if (!isCallersExpanded) (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.03)';
                      }}
                      onMouseLeave={(e) => {
                        if (!isCallersExpanded) (e.currentTarget as HTMLElement).style.background = 'transparent';
                      }}
                    >
                      {/* ID & Selector Summary */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                          <span
                            style={{
                              fontWeight: 600,
                              color: 'var(--text-primary)',
                              fontFamily: 'var(--font-mono)',
                              fontSize: '0.82rem',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              minWidth: 0,
                            }}
                            title={item.item_id}
                          >
                            {item.item_id}
                          </span>
                          <button
                            type="button"
                            onClick={(e) => handleCopyId(item.item_id, e)}
                            style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: copiedId === item.item_id ? '#34d399' : 'var(--text-muted)', padding: '2px', flexShrink: 0 }}
                            title="Sao chép Target ID"
                          >
                            {copiedId === item.item_id ? <Check size={12} /> : <Copy size={12} />}
                          </button>
                        </div>
                        {item.summary && (
                          <div
                            style={{
                              fontSize: '0.75rem',
                              color: 'var(--text-muted)',
                              marginTop: '2px',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                            }}
                            title={item.summary}
                          >
                            <code style={{ fontSize: '0.75rem' }}>{item.summary}</code>
                          </div>
                        )}
                      </td>

                      {/* Type */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        <span
                          style={{
                            fontSize: '0.72rem',
                            padding: '2px 8px',
                            borderRadius: '4px',
                            background: isWeb ? 'rgba(6, 182, 212, 0.12)' : 'rgba(99, 102, 241, 0.12)',
                            color: isWeb ? 'var(--accent-cyan)' : 'var(--accent-indigo)',
                            border: `1px solid ${isWeb ? 'rgba(6, 182, 212, 0.25)' : 'rgba(99, 102, 241, 0.25)'}`,
                            fontWeight: 600,
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '100%',
                          }}
                          title={isWeb ? 'Web Target' : 'App Target'}
                        >
                          {isWeb ? <Globe size={11} style={{ flexShrink: 0 }} /> : <Monitor size={11} style={{ flexShrink: 0 }} />}
                          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{isWeb ? 'Web Target' : 'App Target'}</span>
                        </span>
                      </td>

                      {/* Domain */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        <span
                          style={{
                            fontSize: '0.72rem',
                            padding: '2px 8px',
                            borderRadius: '4px',
                            background: 'rgba(99, 102, 241, 0.12)',
                            color: '#a5b4fc',
                            border: '1px solid rgba(99, 102, 241, 0.25)',
                            fontWeight: 600,
                            display: 'inline-flex',
                            alignItems: 'center',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '100%',
                          }}
                          title={item.domain}
                        >
                          {item.domain}
                        </span>
                      </td>

                      {/* Callers */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        {item.callers_count > 0 ? (
                          <span
                            style={{
                              fontSize: '0.72rem',
                              padding: '2px 8px',
                              borderRadius: '4px',
                              background: 'rgba(16, 185, 129, 0.12)',
                              color: '#34d399',
                              border: '1px solid rgba(16, 185, 129, 0.25)',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              maxWidth: '100%',
                            }}
                            title={`Có ${item.callers_count} Steps gọi`}
                          >
                            <Layers size={11} style={{ flexShrink: 0 }} /> {item.callers_count} Steps gọi
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Chưa sử dụng</span>
                        )}
                      </td>

                      {/* Action buttons */}
                      <td style={{ padding: '12px 16px', textAlign: 'right' }}>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '6px' }}>
                          {/* Sửa trong Target Studio */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              navigate(`/studio/target?path=${encodeURIComponent(item.path)}`);
                            }}
                            style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                          >
                            <Edit3 size={12} />
                            <span>Sửa</span>
                          </button>

                          {/* Lịch sử */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setHistoryTarget({ path: item.path, id: item.item_id });
                            }}
                            style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                          >
                            <History size={12} />
                            <span>Lịch sử</span>
                          </button>

                          {/* Xóa */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDeleteTarget(item);
                            }}
                            disabled={!item.can_delete}
                            style={{
                              padding: '6px 8px',
                              color: item.can_delete ? '#fb7185' : 'var(--text-muted)',
                              borderColor: item.can_delete ? 'rgba(244, 63, 94, 0.3)' : 'var(--border-subtle)',
                            }}
                            title={item.can_delete ? 'Xóa Target' : 'Khóa: Có Step đang phụ thuộc'}
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>

                    {/* Sub-panel when expanded */}
                    {isCallersExpanded && item.callers_count > 0 && (
                      <tr>
                        <td
                          colSpan={5}
                          style={{
                            padding: '16px 24px',
                            background: 'rgba(0,0,0,0.25)',
                            borderBottom: '1px solid var(--border-subtle)',
                          }}
                        >
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                              Các Step đang phụ thuộc ({item.callers.length}):
                            </div>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                              {item.callers.map((c) => (
                                <code
                                  key={c}
                                  style={{
                                    fontSize: '0.75rem',
                                    padding: '3px 8px',
                                    borderRadius: '4px',
                                    background: 'rgba(56, 189, 248, 0.08)',
                                    color: 'var(--accent-cyan)',
                                    border: '1px solid rgba(56, 189, 248, 0.2)',
                                  }}
                                >
                                  {c}
                                </code>
                              ))}
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Editor Modal (Sửa / Tạo Target Mới Qua PR) */}
      {editorModalOpen && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(7, 10, 18, 0.8)',
            backdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '24px',
          }}
        >
          <div
            className="glass-panel"
            style={{
              width: '100%',
              maxWidth: '920px',
              maxHeight: '90vh',
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
              padding: 0,
            }}
          >
            {/* Header */}
            <div
              style={{
                padding: '16px 20px',
                borderBottom: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <Target size={18} color="var(--accent-cyan)" />
                <h3 style={{ margin: 0, fontSize: '1.05rem', color: 'var(--text-primary)' }}>
                  {isCreatingNew ? 'Tạo Target Mới (Qua GitOps PR)' : `Chỉnh Sửa Target: ${editingPath}`}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setEditorModalOpen(false)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
              >
                <X size={18} />
              </button>
            </div>

            {/* Body */}
            <div style={{ padding: '20px', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '6px' }}>
                    Tiêu Đề Pull Request *
                  </label>
                  <input
                    type="text"
                    className="input-control"
                    value={prTitle}
                    onChange={(e) => setPrTitle(e.target.value)}
                    placeholder="vd: Update button selector for checkout"
                    style={{ height: '36px', fontSize: '0.85rem' }}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '6px' }}>
                    Tác Giả (Author) *
                  </label>
                  <input
                    type="text"
                    className="input-control"
                    value={prAuthor}
                    onChange={(e) => setPrAuthor(e.target.value)}
                    style={{ height: '36px', fontSize: '0.85rem' }}
                  />
                </div>
              </div>

              {/* Monaco Editor */}
              <div style={{ borderRadius: 'var(--radius-sm)', overflow: 'hidden', border: '1px solid var(--border-subtle)', height: '340px' }}>
                <Editor
                  height="100%"
                  defaultLanguage="yaml"
                  theme="vs-dark"
                  value={editorContent}
                  onChange={(val) => setEditorContent(val || '')}
                  options={{
                    minimap: { enabled: false },
                    fontSize: 13,
                    lineNumbers: 'on',
                    scrollBeyondLastLine: false,
                    automaticLayout: true,
                    tabSize: 2,
                  }}
                />
              </div>

              {/* Validation Result */}
              {validationResult && (
                <div
                  style={{
                    padding: '12px 16px',
                    borderRadius: 'var(--radius-sm)',
                    background: validationResult.is_valid ? 'rgba(16, 185, 129, 0.12)' : 'rgba(244, 63, 94, 0.12)',
                    border: `1px solid ${validationResult.is_valid ? 'rgba(16, 185, 129, 0.35)' : 'rgba(244, 63, 94, 0.35)'}`,
                    color: validationResult.is_valid ? '#34d399' : '#fb7185',
                    fontSize: '0.82rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600 }}>
                    {validationResult.is_valid ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
                    <span>{validationResult.message}</span>
                  </div>
                </div>
              )}

              {saveSuccessMsg && (
                <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: 'rgba(16, 185, 129, 0.12)', color: '#34d399', fontSize: '0.82rem' }}>
                  {saveSuccessMsg}
                </div>
              )}

              {saveErrorMsg && (
                <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: 'rgba(244, 63, 94, 0.12)', color: '#fb7185', fontSize: '0.82rem' }}>
                  {saveErrorMsg}
                </div>
              )}
            </div>

            {/* Footer */}
            <div
              style={{
                padding: '14px 20px',
                borderTop: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleValidateSyntax}
                disabled={isValidating}
                style={{ padding: '6px 12px', fontSize: '0.8rem' }}
              >
                <Code2 size={13} />
                <span>{isValidating ? 'Đang kiểm tra...' : 'Kiểm Tra Cú Pháp'}</span>
              </button>

              <div style={{ display: 'flex', gap: '10px' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setEditorModalOpen(false)}
                  style={{ padding: '6px 14px', fontSize: '0.8rem' }}
                >
                  Đóng
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleSavePR}
                  disabled={isSavingPR || !hasChanges}
                  style={{ padding: '6px 16px', fontSize: '0.8rem' }}
                >
                  <GitPullRequest size={14} />
                  <span>{isSavingPR ? 'Đang tạo PR...' : 'Lưu & Mở PR'}</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Version History Modal */}
      {historyTarget && (
        <VersionHistoryModal
          isOpen={true}
          filePath={historyTarget.path}
          scenarioId={historyTarget.id}
          onClose={() => setHistoryTarget(null)}
        />
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(7, 10, 18, 0.75)',
            backdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
          }}
        >
          <div
            className="glass-panel"
            style={{
              padding: '24px',
              maxWidth: '500px',
              width: '100%',
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <div
                style={{
                  width: '36px',
                  height: '36px',
                  borderRadius: '8px',
                  background: 'rgba(244, 63, 94, 0.15)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#fb7185',
                }}
              >
                <ShieldAlert size={20} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '1.05rem', color: 'var(--text-primary)' }}>
                  Xác Nhận Xóa Target
                </h3>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  {deleteTarget.item_id}
                </div>
              </div>
            </div>

            <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', margin: 0 }}>
              Bạn có chắc chắn muốn xóa Target này khỏi GitOps repository? Thao tác này sẽ xóa vĩnh viễn file trên đĩa và làm sạch dependency index.
            </p>

            {deleteError && (
              <div style={{ padding: '10px', background: 'rgba(244, 63, 94, 0.1)', color: '#fb7185', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem' }}>
                {deleteError}
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', paddingTop: '8px' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setDeleteTarget(null)}
                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
              >
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={handleDelete}
                disabled={isDeleting}
                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
              >
                {isDeleting ? 'Đang xóa...' : 'Xóa Target'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
