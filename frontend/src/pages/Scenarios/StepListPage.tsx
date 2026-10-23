import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Code2,
  Search,
  Plus,
  Edit3,
  Trash2,
  History,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  RefreshCw,
  MousePointer,
  Keyboard,
  Globe,
} from 'lucide-react';
import { scenarioApi, StepItem } from '../../services/scenario_api';
import { VersionHistoryModal } from '../../components/scenarios/VersionHistoryModal';
import { DomainFilterDropdown } from '../../components/scenarios/DomainFilterDropdown';

export const StepListPage: React.FC = () => {
  const navigate = useNavigate();

  const [steps, setSteps] = useState<StepItem[]>([]);
  const [domains, setDomains] = useState<string[]>([]);
  const [selectedDomain, setSelectedDomain] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [expandedStepId, setExpandedStepId] = useState<string | null>(null);

  // History modal state
  const [historyTarget, setHistoryTarget] = useState<{ path: string; id: string } | null>(null);

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<StepItem | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, [selectedDomain]);

  const loadData = async () => {
    try {
      setIsLoading(true);
      const [doms, stps] = await Promise.all([
        scenarioApi.getDomains(),
        scenarioApi.getSteps(selectedDomain),
      ]);
      setDomains(['ALL', ...doms]);
      setSteps(stps);
    } catch (err: any) {
      console.error('Lỗi tải dữ liệu Steps:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const filteredSteps = steps.filter((st) => {
    const q = searchQuery.toLowerCase();
    return (
      st.step_id.toLowerCase().includes(q) ||
      (st.description && st.description.toLowerCase().includes(q)) ||
      st.type.toLowerCase().includes(q) ||
      st.domain.toLowerCase().includes(q)
    );
  });

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      setIsDeleting(true);
      setDeleteError(null);
      await scenarioApi.deleteScenario(deleteTarget.path);
      setDeleteTarget(null);
      await loadData();
    } catch (err: any) {
      if (err.detail && err.detail.message) {
        setDeleteError(err.detail.message);
      } else {
        setDeleteError(err.message || 'Lỗi khi xóa Step');
      }
    } finally {
      setIsDeleting(false);
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'click':
        return <MousePointer size={12} color="#60a5fa" />;
      case 'fill':
        return <Keyboard size={12} color="#34d399" />;
      case 'goto':
        return <Globe size={12} color="#fbbf24" />;
      default:
        return <Code2 size={12} color="#a78bfa" />;
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Page Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '1.75rem' }}>Steps</h1>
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
              {steps.length} steps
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
            onClick={() => navigate('/studio/step')}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 18px' }}
          >
            <Plus size={18} />
            <span>Tạo Step Mới</span>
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
              placeholder="Tìm theo ID, loại (click, fill)..."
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
              <th style={{ padding: '12px 16px' }}>Mã Step / Chi Tiết</th>
              <th style={{ padding: '12px 16px' }}>Loại (Type)</th>
              <th style={{ padding: '12px 16px' }}>Phân Vùng (Domain)</th>
              <th style={{ padding: '12px 16px' }}>Phụ Thuộc (Callers)</th>
              <th style={{ padding: '12px 16px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Đang tải danh sách Steps...
                </td>
              </tr>
            ) : filteredSteps.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Không tìm thấy Step nào phù hợp với điều kiện tìm kiếm.
                </td>
              </tr>
            ) : (
              filteredSteps.map((st) => {
                const isExpanded = expandedStepId === st.step_id;
                const stepDetailText = st.summary || st.description || 'Chưa có mô tả cho Step này.';

                return (
                  <React.Fragment key={st.step_id}>
                    <tr
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        background: isExpanded ? 'rgba(99, 102, 241, 0.05)' : 'transparent',
                        cursor: 'pointer',
                        transition: 'background 0.15s ease',
                      }}
                      onClick={() => setExpandedStepId(isExpanded ? null : st.step_id)}
                      onMouseEnter={(e) => {
                        if (!isExpanded) (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.03)';
                      }}
                      onMouseLeave={(e) => {
                        if (!isExpanded) (e.currentTarget as HTMLElement).style.background = 'transparent';
                      }}
                    >
                      {/* ID & Summary */}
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
                            title={st.step_id}
                          >
                            {st.step_id}
                          </span>
                        </div>
                        <div
                          style={{
                            fontSize: '0.75rem',
                            color: 'var(--text-muted)',
                            marginTop: '2px',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                          }}
                          title={stepDetailText}
                        >
                          {st.summary ? (
                            <code style={{ fontSize: '0.75rem' }}>{st.summary}</code>
                          ) : (
                            st.description || 'Chưa có mô tả cho Step này.'
                          )}
                        </div>
                      </td>

                      {/* Type badge */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        <span
                          style={{
                            fontSize: '0.72rem',
                            padding: '2px 8px',
                            borderRadius: '4px',
                            background: 'rgba(14, 165, 233, 0.12)',
                            color: '#7dd3fc',
                            border: '1px solid rgba(14, 165, 233, 0.25)',
                            fontWeight: 600,
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '100%',
                          }}
                          title={st.type}
                        >
                          {getTypeIcon(st.type)}
                          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{st.type}</span>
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
                          title={st.domain}
                        >
                          {st.domain}
                        </span>
                      </td>

                      {/* Callers info */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        {st.callers_count > 0 ? (
                          <span
                            style={{
                              fontSize: '0.72rem',
                              padding: '2px 8px',
                              borderRadius: '4px',
                              background: 'rgba(244, 63, 94, 0.15)',
                              color: '#fb7185',
                              border: '1px solid rgba(244, 63, 94, 0.3)',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              maxWidth: '100%',
                            }}
                            title={`Có ${st.callers_count} Action(s) đang gọi Step này: ${(st.callers || []).join(', ')}`}
                          >
                            <ShieldAlert size={11} style={{ flexShrink: 0 }} /> {st.callers_count} Action(s) gọi
                          </span>
                        ) : (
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
                            }}
                          >
                            Độc lập
                          </span>
                        )}
                      </td>

                      {/* Action buttons */}
                      <td style={{ padding: '12px 16px', textAlign: 'right' }}>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '6px' }}>
                          {/* Toggle expand */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setExpandedStepId(isExpanded ? null : st.step_id);
                            }}
                            style={{ padding: '5px 8px', fontSize: '0.75rem' }}
                          >
                            <span>{isExpanded ? 'Thu gọn' : 'Chi tiết'}</span>
                            {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                          </button>

                          {/* Edit */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              navigate(`/studio/step?path=${encodeURIComponent(st.path)}`);
                            }}
                            style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                          >
                            <Edit3 size={12} />
                            <span>Sửa</span>
                          </button>

                          {/* History */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setHistoryTarget({ path: st.path, id: st.step_id });
                            }}
                            style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                          >
                            <History size={12} />
                            <span>Lịch sử</span>
                          </button>

                          {/* Delete */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDeleteTarget(st);
                            }}
                            style={{ padding: '6px 8px', color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>

                    {/* Sub-panel when expanded */}
                    {isExpanded && (
                      <tr>
                        <td
                          colSpan={5}
                          style={{
                            padding: '16px 24px',
                            background: 'rgba(0,0,0,0.25)',
                            borderBottom: '1px solid var(--border-subtle)',
                          }}
                        >
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                            {st.callers_count > 0 ? (
                              <div
                                style={{
                                  padding: '10px 14px',
                                  borderRadius: 'var(--radius-sm)',
                                  background: 'rgba(244, 63, 94, 0.1)',
                                  border: '1px solid rgba(244, 63, 94, 0.25)',
                                  color: '#fb7185',
                                  fontSize: '0.8rem',
                                }}
                              >
                                <strong>Phụ thuộc ({st.callers_count} Actions):</strong>{' '}
                                <code>{st.callers.join(', ')}</code>
                              </div>
                            ) : (
                              <div
                                style={{
                                  padding: '8px 14px',
                                  borderRadius: 'var(--radius-sm)',
                                  background: 'rgba(16, 185, 129, 0.08)',
                                  border: '1px solid rgba(16, 185, 129, 0.2)',
                                  color: '#34d399',
                                  fontSize: '0.8rem',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '6px',
                                }}
                              >
                                <CheckCircle2 size={14} /> Không có Action nào phụ thuộc vào Step này.
                              </div>
                            )}

                            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                              <strong>Đường dẫn file:</strong> <code>{st.path}</code>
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

      {/* Version History Modal */}
      {historyTarget && (
        <VersionHistoryModal
          isOpen={true}
          onClose={() => setHistoryTarget(null)}
          filePath={historyTarget.path}
          scenarioId={historyTarget.id}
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
                <AlertTriangle size={20} />
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: '1.05rem', color: 'var(--text-primary)' }}>
                  Xác nhận xóa Step
                </h3>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  {deleteTarget.step_id}
                </div>
              </div>
            </div>

            {!deleteTarget.can_delete ? (
              <div
                style={{
                  padding: '12px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'rgba(244, 63, 94, 0.1)',
                  border: '1px solid rgba(244, 63, 94, 0.25)',
                  color: '#fb7185',
                  fontSize: '0.82rem',
                }}
              >
                <strong>CHẶN XÓA FAIL-FAST:</strong> Step này đang được sử dụng bởi các Action sau:{' '}
                <code>{deleteTarget.callers.join(', ')}</code>.
              </div>
            ) : (
              <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', margin: 0 }}>
                Bạn có chắc chắn muốn xóa file Step này? Thao tác này sẽ xóa vĩnh viễn file trên đĩa và làm sạch Mục lục dependency.
              </p>
            )}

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
              {deleteTarget.can_delete && (
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={handleDelete}
                  disabled={isDeleting}
                  style={{ padding: '8px 16px', fontSize: '0.85rem' }}
                >
                  {isDeleting ? 'Đang xóa...' : 'Xóa vĩnh viễn'}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
