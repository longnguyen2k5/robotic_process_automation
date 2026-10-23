import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Layers,
  Search,
  Filter,
  Play,
  Edit3,
  Trash2,
  Plus,
  CheckSquare,
  Square,
  ArrowRight,
  ExternalLink,
  AlertCircle,
  AlertTriangle,
  CheckCircle,
  Clock,
  RefreshCw,
  Send,
  XCircle,
} from 'lucide-react';
import { changeApi } from '../../services/change_api';
import { compilerApi } from '../../services/compiler_api';
import { executionApi } from '../../services/execution_api';
import { BatchDispatchResponse, ChangeItem } from '../../types/change';
import { BlueprintListItem } from '../../types/compiler';

export const ChangeManagementPage: React.FC = () => {
  const navigate = useNavigate();

  const [changes, setChanges] = useState<ChangeItem[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [blueprints, setBlueprints] = useState<BlueprintListItem[]>([]);

  // Filter States
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedBlueprintFilter, setSelectedBlueprintFilter] = useState<string>('');

  // Selection State (Multi-select)
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // Loading & Action States
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isBatchRunning, setIsBatchRunning] = useState<boolean>(false);

  // Modal States
  const [batchResult, setBatchResult] = useState<BatchDispatchResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Load Blueprints for Filter & Schema validation
  useEffect(() => {
    compilerApi
      .listBlueprints()
      .then((bps) => setBlueprints(bps))
      .catch((err) => console.error('Lỗi nạp blueprints:', err));
  }, []);

  // Map tra cứu Blueprint theo ID để kiểm tra tính hợp lệ của tham số
  const blueprintMap = useMemo(() => {
    const map = new Map<string, BlueprintListItem>();
    for (const bp of blueprints) {
      map.set(bp.blueprint_id, bp);
    }
    return map;
  }, [blueprints]);

  // Hàm kiểm tra trạng thái thừa/thiếu tham số của Change so với Blueprint
  const getChangeSchemaStatus = useCallback(
    (change: ChangeItem) => {
      const bp = blueprintMap.get(change.blueprint_id);
      if (!bp || !bp.inputs) {
        return { isKnown: false, missingFields: [], obsoleteFields: [] };
      }
      const inputs = change.inputs || {};
      const missing = bp.inputs.filter(
        (k) =>
          !(k in inputs) ||
          inputs[k] === null ||
          inputs[k] === undefined ||
          String(inputs[k]).trim() === ''
      );
      const obsolete = Object.keys(inputs).filter((k) => !bp.inputs!.includes(k));
      return { isKnown: true, missingFields: missing, obsoleteFields: obsolete };
    },
    [blueprintMap]
  );

  // Fetch Changes
  const fetchChanges = useCallback(() => {
    setIsLoading(true);
    setErrorMessage(null);

    changeApi
      .listChanges({
        search: searchTerm.trim() || undefined,
        blueprint_id: selectedBlueprintFilter || undefined,
        page_size: 100,
      })
      .then((res) => {
        setChanges(res.items);
        setTotalCount(res.total);
        // Clear selected IDs if they no longer exist
        setSelectedIds((prev) => prev.filter((id) => res.items.some((item) => item.id === id)));
      })
      .catch((err) => {
        setErrorMessage(err.message || 'Lỗi khi tải danh sách kịch bản.');
      })
      .finally(() => setIsLoading(false));
  }, [searchTerm, selectedBlueprintFilter]);

  useEffect(() => {
    fetchChanges();
  }, [fetchChanges]);

  // Selection Handlers
  const handleToggleSelectAll = () => {
    if (selectedIds.length === changes.length && changes.length > 0) {
      setSelectedIds([]);
    } else {
      setSelectedIds(changes.map((c) => c.id));
    }
  };

  const handleToggleSelectOne = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const [isBatchConfirmOpen, setIsBatchConfirmOpen] = useState<boolean>(false);

  // Batch Run Selected Changes
  const handleBatchRun = async () => {
    if (selectedIds.length === 0) return;

    // Chặn chạy nếu có bất kỳ kịch bản nào đang thiếu tham số bắt buộc
    const incompleteChanges = selectedIds
      .map((id) => changes.find((c) => c.id === id))
      .filter(Boolean)
      .filter((c) => getChangeSchemaStatus(c!).missingFields.length > 0);

    if (incompleteChanges.length > 0) {
      setErrorMessage(
        `Có ${incompleteChanges.length} kịch bản đang thiếu tham số bắt buộc của Blueprint ([${incompleteChanges
          .map((c) => c!.name)
          .join(', ')}]). Vui lòng cập nhật trước khi kích hoạt hàng loạt.`
      );
      setIsBatchConfirmOpen(false);
      return;
    }

    setIsBatchRunning(true);
    setErrorMessage(null);
    setBatchResult(null);
    setIsBatchConfirmOpen(false);

    try {
      const res = await executionApi.dispatch({
        change_ids: selectedIds,
        dry_run: false,
      });
      setBatchResult({
        total: res.total,
        successful_count: res.successful_count,
        failed_count: res.failed_count,
        batch_id: res.batch_id ?? null,
        items: res.items.map((it) => ({
          change_id: it.change_id || '',
          change_name: it.change_name || '',
          blueprint_id: it.blueprint_id,
          workflow_id: it.workflow_id,
          run_name: it.run_name,
          status: it.status,
          message: it.message,
          error_message: it.error_message,
        })),
      });
      setSelectedIds([]);
      fetchChanges(); // Refresh list to update last run status
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi kích hoạt chạy hàng loạt kịch bản.');
    } finally {
      setIsBatchRunning(false);
    }
  };


  // Poll batch executions while batchResult is open and has batch_id
  useEffect(() => {
    if (!batchResult?.batch_id) return;

    let isSubscribed = true;
    const interval = setInterval(async () => {
      try {
        const batchRuns = await executionApi.getBatchExecutions(batchResult.batch_id!);
        if (!isSubscribed) return;

        setBatchResult((prev) => {
          if (!prev || prev.batch_id !== batchResult.batch_id) return prev;
          let updatedAny = false;
          const newItems = prev.items.map((item) => {
            const run = batchRuns.find((r) => r.change_id === item.change_id);
            if (run) {
              const newStatus = run.status;
              const newWfId = run.workflow_id || item.workflow_id;
              if (newStatus !== item.status || newWfId !== item.workflow_id) {
                updatedAny = true;
                return {
                  ...item,
                  status: newStatus,
                  workflow_id: newWfId,
                };
              }
            }
            return item;
          });

          if (!updatedAny) return prev;

          const successfulCount = newItems.filter(
            (i) => i.status === 'COMPLETED' || i.status === 'SUCCESS' || i.status === 'DISPATCHED' || i.status === 'RUNNING'
          ).length;
          const failedCount = newItems.filter((i) => i.status === 'FAILED').length;

          return {
            ...prev,
            items: newItems,
            successful_count: successfulCount,
            failed_count: failedCount,
          };
        });

        // Check if all runs reached terminal state
        const allTerminal =
          batchRuns.length > 0 &&
          batchRuns.every(
            (r) => r.status === 'COMPLETED' || r.status === 'SUCCESS' || r.status === 'FAILED'
          );
        if (allTerminal && batchRuns.length >= batchResult.items.length) {
          clearInterval(interval);
          fetchChanges();
        }
      } catch (e) {
        console.error('Error polling batch executions:', e);
      }
    }, 3000);

    return () => {
      isSubscribed = false;
      clearInterval(interval);
    };
  }, [batchResult?.batch_id, fetchChanges]);

  // Delete Change
  const handleDelete = async (change: ChangeItem) => {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa kịch bản "${change.name}"?`)) {
      return;
    }

    try {
      await changeApi.deleteChange(change.id);
      fetchChanges();
    } catch (err: any) {
      setErrorMessage(err.message || `Lỗi khi xóa kịch bản "${change.name}".`);
    }
  };

  const isAllSelected = changes.length > 0 && selectedIds.length === changes.length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '1.75rem' }}>Changes</h1>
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
              {totalCount} kịch bản đã lưu
            </span>
          </div>
        </div>

        <div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate('/dispatcher', { state: { from: 'changes' } })}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 18px' }}
          >
            <Plus size={18} />
            <span>Tạo Mới Change</span>
          </button>
        </div>
      </div>

      {/* Filter & Search Toolbar */}
      <div
        className="glass-panel"
        style={{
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
              placeholder="Tìm kiếm theo tên kịch bản..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{ paddingLeft: '36px', height: '38px', fontSize: '0.875rem' }}
            />
          </div>

          {/* Blueprint Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Filter size={16} color="var(--text-muted)" />
            <select
              className="input-control"
              value={selectedBlueprintFilter}
              onChange={(e) => setSelectedBlueprintFilter(e.target.value)}
              style={{ height: '38px', minWidth: '220px', fontSize: '0.85rem' }}
            >
              <option value="">-- Tất cả Blueprints --</option>
              {blueprints.map((bp) => (
                <option key={bp.blueprint_id} value={bp.blueprint_id}>
                  {bp.blueprint_id}
                </option>
              ))}
            </select>
          </div>

          {(searchTerm || selectedBlueprintFilter) && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setSearchTerm('');
                setSelectedBlueprintFilter('');
              }}
              style={{ padding: '6px 12px', fontSize: '0.8rem' }}
            >
              Xóa bộ lọc
            </button>
          )}
        </div>

        {/* Refresh Button */}
        <button
          type="button"
          className="btn btn-secondary"
          onClick={fetchChanges}
          title="Tải lại danh sách"
          style={{ padding: '8px 12px' }}
        >
          <RefreshCw size={16} className={isLoading ? 'animate-spin' : ''} />
        </button>
      </div>

      {/* Error Message */}
      {errorMessage && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(244, 63, 94, 0.15)',
            border: '1px solid rgba(244, 63, 94, 0.3)',
            color: '#fb7185',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <AlertCircle size={18} />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Table Panel */}
      <div className="glass-panel" style={{ overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
          <thead>
            <tr
              style={{
                borderBottom: '1px solid var(--border-subtle)',
                background: 'rgba(255, 255, 255, 0.02)',
                color: 'var(--text-muted)',
                fontSize: '0.75rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
              }}
            >
              <th style={{ padding: '14px 18px', width: '48px', textAlign: 'center' }}>
                <button
                  type="button"
                  onClick={handleToggleSelectAll}
                  style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
                  title={isAllSelected ? 'Bỏ chọn tất cả' : 'Chọn tất cả'}
                >
                  {isAllSelected ? <CheckSquare size={18} color="var(--accent-indigo)" /> : <Square size={18} />}
                </button>
              </th>
              <th style={{ padding: '14px 18px' }}>Tên Change / Mô Tả</th>
              <th style={{ padding: '14px 18px' }}>Blueprint Liên Kết</th>
              <th style={{ padding: '14px 18px' }}>Lần Chạy Gần Nhất</th>
              <th style={{ padding: '14px 18px' }}>Ngày Tạo</th>
              <th style={{ padding: '14px 18px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  Đang tải danh sách Changes...
                </td>
              </tr>
            ) : changes.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  Chưa có Change nào được lưu. Bạn có thể bấm "+ Tạo Mới Change" để cấu hình kịch bản.
                </td>
              </tr>
            ) : (
              changes.map((change) => {
                const isSelected = selectedIds.includes(change.id);
                const { missingFields } = getChangeSchemaStatus(change);
                const isMissing = missingFields.length > 0;

                return (
                  <tr
                    key={change.id}
                    onClick={() => navigate(`/dispatcher?change_id=${change.id}`, { state: { from: 'changes' } })}
                    title="Bấm vào dòng để mở cấu hình, sửa tham số, đặt lịch hoặc chạy trong Dispatcher"
                    style={{
                      borderBottom: '1px solid var(--border-subtle)',
                      background: isSelected ? 'rgba(99, 102, 241, 0.08)' : 'transparent',
                      cursor: 'pointer',
                      transition: 'background 0.15s ease',
                    }}
                    onMouseEnter={(e) => {
                      if (!isSelected) (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.03)';
                    }}
                    onMouseLeave={(e) => {
                      if (!isSelected) (e.currentTarget as HTMLElement).style.background = 'transparent';
                    }}
                  >
                    {/* Checkbox */}
                    <td style={{ padding: '14px 18px', textAlign: 'center' }}>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleToggleSelectOne(change.id);
                        }}
                        style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
                      >
                        {isSelected ? (
                          <CheckSquare size={18} color="var(--accent-indigo)" />
                        ) : (
                          <Square size={18} />
                        )}
                      </button>
                    </td>

                    {/* Name & Description & Missing Fields Warning */}
                    <td style={{ padding: '14px 18px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{change.name}</span>
                        <ArrowRight size={13} color="var(--accent-indigo)" style={{ opacity: 0.7 }} />
                      </div>
                      {change.description && (
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                          {change.description}
                        </div>
                      )}
                      {isMissing && (
                        <div
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                            padding: '2px 6px',
                            borderRadius: '4px',
                            background: 'rgba(245, 158, 11, 0.15)',
                            color: '#fbbf24',
                            border: '1px solid rgba(245, 158, 11, 0.35)',
                            fontSize: '0.7rem',
                            fontWeight: 600,
                            marginTop: '4px',
                          }}
                          title={`Blueprint yêu cầu thêm các trường: [${missingFields.join(', ')}]`}
                        >
                          <AlertTriangle size={11} />
                          <span>Thiếu {missingFields.length} tham số bắt buộc</span>
                        </div>
                      )}
                    </td>

                    {/* Blueprint ID */}
                    <td style={{ padding: '14px 18px' }}>
                      <code
                        style={{
                          fontSize: '0.78rem',
                          background: 'rgba(255,255,255,0.05)',
                          padding: '3px 6px',
                          borderRadius: '4px',
                          color: 'var(--accent-cyan)',
                        }}
                      >
                        {change.blueprint_id}
                      </code>
                    </td>

                    {/* Last Run Status */}
                    <td style={{ padding: '14px 18px' }}>
                      {change.last_run ? (
                        <div
                          style={{ cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '6px' }}
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/executions/${change.last_run?.run_id}`);
                          }}
                          title="Bấm để xem chi tiết lượt chạy"
                        >
                          <span
                            style={{
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              padding: '2px 8px',
                              borderRadius: '6px',
                              background:
                                change.last_run.status === 'SUCCESS'
                                  ? 'rgba(16, 185, 129, 0.15)'
                                  : change.last_run.status === 'RUNNING'
                                    ? 'rgba(6, 182, 212, 0.15)'
                                    : 'rgba(244, 63, 94, 0.15)',
                              color:
                                change.last_run.status === 'SUCCESS'
                                  ? '#34d399'
                                  : change.last_run.status === 'RUNNING'
                                    ? '#38bdf8'
                                    : '#fb7185',
                            }}
                          >
                            {change.last_run.status}
                          </span>
                          <ExternalLink size={12} color="var(--text-muted)" />
                        </div>
                      ) : (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Chưa chạy</span>
                      )}
                    </td>

                    {/* Created Date */}
                    <td style={{ padding: '14px 18px', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                      {new Date(change.created_at).toLocaleDateString('vi-VN')}
                    </td>

                    {/* Action Buttons */}
                    <td style={{ padding: '14px 18px', textAlign: 'right' }}>
                      <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '8px' }}>
                        {/* Edit in Dispatcher Button */}
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/dispatcher?change_id=${change.id}`, { state: { from: 'changes' } });
                          }}
                          title="Mở kịch bản trong Dispatcher để sửa thông tin, đặt lịch hoặc chạy"
                          style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                        >
                          <Edit3 size={12} />
                          <span>Sửa</span>
                        </button>

                        {/* Delete Button */}
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDelete(change);
                          }}
                          title="Xóa Change này"
                          style={{ padding: '6px 10px', color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Floating Batch Action Bar */}
      {selectedIds.length > 0 && (
        <div
          style={{
            position: 'sticky',
            bottom: '24px',
            padding: '14px 24px',
            borderRadius: 'var(--radius-lg)',
            background: 'rgba(30, 41, 59, 0.95)',
            backdropFilter: 'blur(12px)',
            border: '1px solid var(--accent-indigo)',
            boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5), 0 0 15px rgba(99, 102, 241, 0.3)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            zIndex: 100,
            animation: 'fadeInUp 0.2s ease-out',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span
              style={{
                width: '28px',
                height: '28px',
                borderRadius: '50%',
                background: 'var(--accent-indigo)',
                color: '#ffffff',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 700,
                fontSize: '0.85rem',
              }}
            >
              {selectedIds.length}
            </span>
            <span style={{ fontSize: '0.9rem', fontWeight: 600, color: '#ffffff' }}>
              Đã chọn {selectedIds.length} kịch bản để kích hoạt xử lý hàng loạt
            </span>
            <button
              type="button"
              onClick={() => setSelectedIds([])}
              style={{
                background: 'transparent',
                border: 'none',
                color: 'var(--text-muted)',
                cursor: 'pointer',
                fontSize: '0.8rem',
                textDecoration: 'underline',
              }}
            >
              Bỏ chọn tất cả
            </button>
          </div>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setIsBatchConfirmOpen(true)}
            disabled={isBatchRunning}
            style={{
              padding: '10px 24px',
              fontSize: '0.9rem',
              boxShadow: '0 0 16px rgba(99, 102, 241, 0.5)',
            }}
          >
            <Send size={16} />
            <span>
              {isBatchRunning
                ? 'Đang kích hoạt hàng loạt...'
                : `Kích Hoạt ${selectedIds.length} Kịch Bản Đã Chọn`}
            </span>
          </button>
        </div>
      )}

      {/* Batch Run Confirmation Modal */}
      {isBatchConfirmOpen && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(0,0,0,0.75)',
            backdropFilter: 'blur(6px)',
            zIndex: 1100,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '24px',
          }}
        >
          <div
            className="glass-panel"
            style={{
              width: '100%',
              maxWidth: '560px',
              borderRadius: 'var(--radius-lg)',
              overflow: 'hidden',
              display: 'flex',
              flexDirection: 'column',
              boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7)',
            }}
          >
            <div
              style={{
                padding: '20px 24px',
                borderBottom: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <Send size={20} color="var(--accent-indigo)" />
                <h3 style={{ fontSize: '1.15rem' }}>Xác Nhận Kích Hoạt Hàng Loạt</h3>
              </div>
              <button
                type="button"
                onClick={() => setIsBatchConfirmOpen(false)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
              >
                ✕
              </button>
            </div>

            <div style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                Bạn đang chuẩn bị kích hoạt <strong>{selectedIds.length}</strong> kịch bản đã chọn trên Temporal Server:
              </div>

              {/* Selected List Preview */}
              <div
                style={{
                  maxHeight: '180px',
                  overflowY: 'auto',
                  background: 'rgba(0,0,0,0.25)',
                  borderRadius: 'var(--radius-md)',
                  padding: '10px 14px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '6px',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                {selectedIds.map((id) => {
                  const c = changes.find((it) => it.id === id);
                  if (!c) return null;
                  return (
                    <div
                      key={id}
                      style={{
                        fontSize: '0.82rem',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '4px 0',
                        borderBottom: '1px dashed rgba(255,255,255,0.05)',
                      }}
                    >
                      <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{c.name}</span>
                      <code style={{ fontSize: '0.72rem', color: 'var(--accent-cyan)' }}>{c.blueprint_id}</code>
                    </div>
                  );
                })}
              </div>

              {/* Clarification Callout regarding Dry-Run */}
              <div
                style={{
                  padding: '12px 14px',
                  borderRadius: 'var(--radius-md)',
                  background: 'rgba(245, 158, 11, 0.12)',
                  border: '1px solid rgba(245, 158, 11, 0.3)',
                  color: '#fbbf24',
                  fontSize: '0.8rem',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '10px',
                  lineHeight: '1.4',
                }}
              >
                <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
                <div>
                  <strong>Chế độ kích hoạt: Chạy Thật (Live Run).</strong> Chạy hàng loạt sẽ tác động trực tiếp vào các hệ thống mục tiêu. Tính năng <em>Dry-Run (Chạy Thử)</em> chỉ được dùng khi kiểm tra từng kịch bản đơn lẻ bên trong Dispatcher để xác thực tham số.
                </div>
              </div>
            </div>

            <div
              style={{
                padding: '16px 24px',
                borderTop: '1px solid var(--border-subtle)',
                background: 'rgba(0,0,0,0.2)',
                display: 'flex',
                justifyContent: 'flex-end',
                gap: '12px',
              }}
            >
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setIsBatchConfirmOpen(false)}
                disabled={isBatchRunning}
              >
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleBatchRun}
                disabled={isBatchRunning}
                style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
              >
                <Send size={16} />
                <span>{isBatchRunning ? 'Đang kích hoạt...' : `Xác Nhận Kích Hoạt (${selectedIds.length} Kịch Bản)`}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Batch Run Result Modal */}
      {batchResult && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(0,0,0,0.75)',
            backdropFilter: 'blur(6px)',
            zIndex: 1100,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '24px',
          }}
        >
          <div
            className="glass-panel"
            style={{
              width: '100%',
              maxWidth: '640px',
              maxHeight: '85vh',
              display: 'flex',
              flexDirection: 'column',
              borderRadius: 'var(--radius-lg)',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                padding: '20px 24px',
                borderBottom: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <CheckCircle size={22} color="var(--accent-emerald)" />
                <h3 style={{ fontSize: '1.15rem' }}>Kết Quả Kích Hoạt Hàng Loạt</h3>
              </div>
              <button
                type="button"
                onClick={() => setBatchResult(null)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
              >
                ✕
              </button>
            </div>

            <div style={{ padding: '20px 24px', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                <div>
                  Đã gửi yêu cầu kích hoạt cho <strong>{batchResult.total}</strong> kịch bản:
                  {' '}<span style={{ color: 'var(--accent-emerald)' }}>{batchResult.successful_count} thành công</span>,
                  {' '}<span style={{ color: 'var(--accent-rose)' }}>{batchResult.failed_count} lỗi</span>.
                </div>
                {batchResult.batch_id && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.75rem', color: 'var(--accent-cyan)' }}>
                    <RefreshCw size={12} className="animate-spin" />
                    <span>Tự động cập nhật tiến độ</span>
                  </div>
                )}
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {batchResult.items.map((item) => {
                  const isSuccess = item.status === 'COMPLETED' || item.status === 'SUCCESS';
                  const isFailed = item.status === 'FAILED';
                  const isRunning = item.status === 'RUNNING';

                  return (
                    <div
                      key={item.change_id}
                      style={{
                        padding: '12px 16px',
                        borderRadius: 'var(--radius-md)',
                        background: isSuccess
                          ? 'rgba(16, 185, 129, 0.08)'
                          : isFailed
                            ? 'rgba(244, 63, 94, 0.08)'
                            : isRunning
                              ? 'rgba(6, 182, 212, 0.08)'
                              : 'rgba(99, 102, 241, 0.08)',
                        border: `1px solid ${isSuccess
                            ? 'rgba(16, 185, 129, 0.25)'
                            : isFailed
                              ? 'rgba(244, 63, 94, 0.25)'
                              : isRunning
                                ? 'rgba(6, 182, 212, 0.35)'
                                : 'rgba(99, 102, 241, 0.25)'
                          }`,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                      }}
                    >
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span style={{ fontWeight: 600, fontSize: '0.875rem' }}>{item.change_name}</span>
                          <span
                            style={{
                              fontSize: '0.68rem',
                              fontWeight: 700,
                              padding: '1px 6px',
                              borderRadius: '4px',
                              textTransform: 'uppercase',
                              background: isSuccess
                                ? 'rgba(16, 185, 129, 0.2)'
                                : isFailed
                                  ? 'rgba(244, 63, 94, 0.2)'
                                  : isRunning
                                    ? 'rgba(6, 182, 212, 0.2)'
                                    : 'rgba(99, 102, 241, 0.2)',
                              color: isSuccess
                                ? '#34d399'
                                : isFailed
                                  ? '#fb7185'
                                  : isRunning
                                    ? '#38bdf8'
                                    : '#a5b4fc',
                              border: `1px solid ${isSuccess
                                  ? 'rgba(16, 185, 129, 0.4)'
                                  : isFailed
                                    ? 'rgba(244, 63, 94, 0.4)'
                                    : isRunning
                                      ? 'rgba(6, 182, 212, 0.4)'
                                      : 'rgba(99, 102, 241, 0.4)'
                                }`,
                            }}
                          >
                            {item.status}
                          </span>
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                          {item.blueprint_id}
                          {item.workflow_id && (
                            <span style={{ marginLeft: '8px', color: 'var(--accent-cyan)', fontFamily: 'monospace' }}>
                              WF: {item.workflow_id}
                            </span>
                          )}
                        </div>
                        {item.error_message && (
                          <div style={{ fontSize: '0.75rem', color: 'var(--accent-rose)', marginTop: '2px' }}>
                            Lỗi: {item.error_message}
                          </div>
                        )}
                      </div>

                      {item.workflow_id && (
                        <button
                          type="button"
                          className="btn btn-secondary"
                          style={{ padding: '6px 12px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '4px' }}
                          onClick={() => {
                            setBatchResult(null);
                            navigate(`/executions/by-wf/${item.workflow_id}`);
                          }}
                        >
                          <span>Xem tiến độ</span>
                          <ArrowRight size={14} />
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div
              style={{
                padding: '14px 24px',
                borderTop: '1px solid var(--border-subtle)',
                display: 'flex',
                justifyContent: 'flex-end',
                gap: '12px',
                background: 'rgba(0,0,0,0.2)',
              }}
            >
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setBatchResult(null)}
              >
                Đóng
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  setBatchResult(null);
                  navigate('/dashboard');
                }}
              >
                <span>Tới Dashboard Thực Thi</span>
                <ArrowRight size={16} />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
