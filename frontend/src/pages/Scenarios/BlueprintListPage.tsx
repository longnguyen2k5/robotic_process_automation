import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Layers,
  Search,
  Plus,
  Edit3,
  Trash2,
  History,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  ShieldAlert,
  RefreshCw,
  ExternalLink,
  Filter,
} from 'lucide-react';
import { scenarioApi, BlueprintItem } from '../../services/scenario_api';
import { VersionHistoryModal } from '../../components/scenarios/VersionHistoryModal';
import { DomainFilterDropdown } from '../../components/scenarios/DomainFilterDropdown';

export const BlueprintListPage: React.FC = () => {
  const navigate = useNavigate();

  const [blueprints, setBlueprints] = useState<BlueprintItem[]>([]);
  const [domains, setDomains] = useState<string[]>([]);
  const [selectedDomain, setSelectedDomain] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [expandedBpId, setExpandedBpId] = useState<string | null>(null);

  // History modal state
  const [historyTarget, setHistoryTarget] = useState<{ path: string; id: string } | null>(null);

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<BlueprintItem | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, [selectedDomain]);

  const loadData = async () => {
    try {
      setIsLoading(true);
      const [doms, bps] = await Promise.all([
        scenarioApi.getDomains(),
        scenarioApi.getBlueprints(selectedDomain),
      ]);
      setDomains(['ALL', ...doms]);
      setBlueprints(bps);
    } catch (err: any) {
      console.error('Lỗi tải dữ liệu Blueprints:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const filteredBlueprints = blueprints.filter((bp) => {
    const q = searchQuery.toLowerCase();
    return (
      bp.blueprint_id.toLowerCase().includes(q) ||
      (bp.description && bp.description.toLowerCase().includes(q)) ||
      bp.domain.toLowerCase().includes(q)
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
        setDeleteError(err.message || 'Lỗi khi xóa Blueprint');
      }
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
            <h1 style={{ fontSize: '1.75rem' }}>Blueprints</h1>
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
              {blueprints.length} blueprints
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
            onClick={() => navigate('/studio/blueprint')}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 18px' }}
          >
            <Plus size={18} />
            <span>Tạo Blueprint Mới</span>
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
              placeholder="Tìm theo ID, mô tả..."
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
            <col style={{ width: '13%' }} />
            <col style={{ width: '22%' }} />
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
              <th style={{ padding: '12px 16px' }}>Mã Blueprint / Mô Tả</th>
              <th style={{ padding: '12px 16px' }}>Phân Vùng (Domain)</th>
              <th style={{ padding: '12px 16px' }}>Actions</th>
              <th style={{ padding: '12px 16px' }}>Fallback</th>
              <th style={{ padding: '12px 16px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Đang tải danh sách Blueprints...
                </td>
              </tr>
            ) : filteredBlueprints.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Không tìm thấy Blueprint nào phù hợp với điều kiện tìm kiếm.
                </td>
              </tr>
            ) : (
              filteredBlueprints.map((bp) => {
                const isExpanded = expandedBpId === bp.blueprint_id;

                return (
                  <React.Fragment key={bp.blueprint_id}>
                    <tr
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        background: isExpanded ? 'rgba(99, 102, 241, 0.05)' : 'transparent',
                        cursor: 'pointer',
                        transition: 'background 0.15s ease',
                      }}
                      onClick={() => setExpandedBpId(isExpanded ? null : bp.blueprint_id)}
                      onMouseEnter={(e) => {
                        if (!isExpanded) (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.03)';
                      }}
                      onMouseLeave={(e) => {
                        if (!isExpanded) (e.currentTarget as HTMLElement).style.background = 'transparent';
                      }}
                    >
                      {/* ID & Description */}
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
                            title={bp.blueprint_id}
                          >
                            {bp.blueprint_id}
                          </span>
                          {!bp.can_delete && (
                            <span
                              style={{
                                fontSize: '0.68rem',
                                padding: '1px 6px',
                                borderRadius: '4px',
                                background: 'rgba(244, 63, 94, 0.15)',
                                color: '#fb7185',
                                border: '1px solid rgba(244, 63, 94, 0.3)',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '3px',
                                flexShrink: 0,
                              }}
                              title={`Đang làm Fallback bởi: ${bp.fallback_callers.join(', ')}`}
                            >
                              <ShieldAlert size={11} /> Fallback ({bp.fallback_callers.length})
                            </span>
                          )}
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
                          title={bp.description || 'Chưa có mô tả cho Blueprint này.'}
                        >
                          {bp.description || 'Chưa có mô tả cho Blueprint này.'}
                        </div>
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
                          title={bp.domain}
                        >
                          {bp.domain}
                        </span>
                      </td>

                      {/* Actions Count */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        <span
                          style={{
                            fontSize: '0.72rem',
                            padding: '2px 8px',
                            borderRadius: '4px',
                            background: 'rgba(255,255,255,0.05)',
                            color: 'var(--text-secondary)',
                            display: 'inline-flex',
                            alignItems: 'center',
                          }}
                        >
                          {bp.actions_summary.total_actions} actions
                        </span>
                      </td>

                      {/* Fallback */}
                      <td style={{ padding: '12px 16px', overflow: 'hidden' }}>
                        {bp.fallback_blueprint_id ? (
                          <span
                            style={{
                              fontSize: '0.72rem',
                              padding: '2px 8px',
                              borderRadius: '4px',
                              background: 'rgba(245, 158, 11, 0.15)',
                              color: '#fbbf24',
                              border: '1px solid rgba(245, 158, 11, 0.3)',
                              display: 'inline-flex',
                              alignItems: 'center',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              maxWidth: '100%',
                            }}
                            title={`Fallback: ${bp.fallback_blueprint_id}`}
                          >
                            Có Fallback
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>—</span>
                        )}
                      </td>

                      {/* Action Buttons */}
                      <td style={{ padding: '12px 16px', textAlign: 'right' }}>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '6px' }}>
                          {/* Toggle expand */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              setExpandedBpId(isExpanded ? null : bp.blueprint_id);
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
                              navigate(`/studio/blueprint?path=${encodeURIComponent(bp.path)}`);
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
                              setHistoryTarget({ path: bp.path, id: bp.blueprint_id });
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
                              setDeleteTarget(bp);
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
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                            {/* Chặn Xóa cảnh báo */}
                            {!bp.can_delete && (
                              <div
                                style={{
                                  padding: '10px 14px',
                                  borderRadius: 'var(--radius-sm)',
                                  background: 'rgba(244, 63, 94, 0.1)',
                                  border: '1px solid rgba(244, 63, 94, 0.25)',
                                  color: '#fb7185',
                                  fontSize: '0.8rem',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '8px',
                                }}
                              >
                                <ShieldAlert size={16} />
                                <span>
                                  <strong>Chặn Xóa:</strong> Đang được dùng làm Fallback bởi: <code>{bp.fallback_callers.join(', ')}</code>
                                </span>
                              </div>
                            )}

                            {/* Actions Grouped */}
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '14px' }}>
                              {/* Init */}
                              <div style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)', padding: '12px' }}>
                                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '8px' }}>
                                  1. Init ({bp.actions_summary.init.length})
                                </div>
                                {bp.actions_summary.init.length === 0 ? (
                                  <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>Không có</div>
                                ) : (
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                    {bp.actions_summary.init.map((act, i) => (
                                      <div key={i} style={{ fontSize: '0.78rem', padding: '4px 8px', background: 'rgba(0,0,0,0.2)', borderRadius: '4px' }}>
                                        <span style={{ fontWeight: 600, color: '#a5b4fc' }}>{act.name}</span> &rarr;{' '}
                                        <code style={{ color: 'var(--accent-cyan)' }}>{act.action_id}</code>
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>

                              {/* Process */}
                              <div style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)', padding: '12px' }}>
                                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--accent-cyan)', textTransform: 'uppercase', marginBottom: '8px' }}>
                                  2. Process ({bp.actions_summary.process.length})
                                </div>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                  {bp.actions_summary.process.map((act, i) => (
                                    <div key={i} style={{ fontSize: '0.78rem', padding: '4px 8px', background: 'rgba(0,0,0,0.2)', borderRadius: '4px' }}>
                                      <span style={{ fontWeight: 600, color: '#38bdf8' }}>{act.name}</span> &rarr;{' '}
                                      <code style={{ color: 'var(--accent-cyan)' }}>{act.action_id}</code>
                                    </div>
                                  ))}
                                </div>
                              </div>

                              {/* End */}
                              <div style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)', padding: '12px' }}>
                                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#34d399', textTransform: 'uppercase', marginBottom: '8px' }}>
                                  3. End ({bp.actions_summary.end.length})
                                </div>
                                {bp.actions_summary.end.length === 0 ? (
                                  <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>Không có</div>
                                ) : (
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                    {bp.actions_summary.end.map((act, i) => (
                                      <div key={i} style={{ fontSize: '0.78rem', padding: '4px 8px', background: 'rgba(0,0,0,0.2)', borderRadius: '4px' }}>
                                        <span style={{ fontWeight: 600, color: '#34d399' }}>{act.name}</span> &rarr;{' '}
                                        <code style={{ color: 'var(--accent-cyan)' }}>{act.action_id}</code>
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            </div>

                            {/* Tags */}
                            <div style={{ display: 'flex', gap: '20px', fontSize: '0.78rem', color: 'var(--text-muted)', paddingTop: '6px', borderTop: '1px solid var(--border-subtle)' }}>
                              <div>
                                <strong>Inputs ({bp.inputs.length}):</strong>{' '}
                                {bp.inputs.length > 0 ? bp.inputs.join(', ') : 'Không có'}
                              </div>
                              <div>
                                <strong>Outputs ({bp.outputs.length}):</strong>{' '}
                                {bp.outputs.length > 0 ? bp.outputs.join(', ') : 'Không có'}
                              </div>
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
                  Xác nhận xóa Blueprint
                </h3>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  {deleteTarget.blueprint_id}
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
                <strong>CHẶN XÓA FAIL-FAST:</strong> Blueprint này đang được sử dụng làm Fallback bởi:{' '}
                <code>{deleteTarget.fallback_callers.join(', ')}</code>.
              </div>
            ) : (
              <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', margin: 0 }}>
                Bạn có chắc chắn muốn xóa file Blueprint này? Thao tác này sẽ xóa vĩnh viễn file trên đĩa và làm sạch Mục lục dependency.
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
