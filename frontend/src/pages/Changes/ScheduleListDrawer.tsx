import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  X,
  Clock,
  Play,
  Pause,
  Trash2,
  RefreshCw,
  AlertCircle,
  Calendar,
  Layers,
  CheckCircle2,
  Zap,
  ArrowRight,
  ExternalLink,
} from 'lucide-react';
import { scheduleApi } from '../../services/schedule_api';
import { ScheduleItem } from '../../types/schedule';

interface ScheduleListDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ScheduleListDrawer: React.FC<ScheduleListDrawerProps> = ({
  isOpen,
  onClose,
}) => {
  const navigate = useNavigate();
  const [schedules, setSchedules] = useState<ScheduleItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [triggeredWfId, setTriggeredWfId] = useState<string | null>(null);

  const fetchSchedules = useCallback(() => {
    setIsLoading(true);
    setErrorMessage(null);
    scheduleApi
      .listSchedules({ sync_temporal: true })
      .then((items) => setSchedules(items))
      .catch((err) => {
        console.error('Lỗi khi tải danh sách lịch trình:', err);
        setErrorMessage('Không thể tải danh sách lịch trình từ hệ thống.');
      })
      .finally(() => setIsLoading(false));
  }, []);

  useEffect(() => {
    if (isOpen) {
      fetchSchedules();
      setSuccessMessage(null);
      setTriggeredWfId(null);
    }
  }, [isOpen, fetchSchedules]);

  if (!isOpen) return null;

  const handleToggleActive = async (schedule: ScheduleItem) => {
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    setTriggeredWfId(null);
    try {
      await scheduleApi.toggleSchedule(schedule.id, !schedule.is_active);
      if (schedule.is_active) {
        setSuccessMessage(`Đã tạm dừng lịch trình '${schedule.name}'.`);
      } else {
        setSuccessMessage(`Đã kích hoạt lại lịch trình '${schedule.name}'.`);
      }

      fetchSchedules();
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Thao tác thất bại.');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleTriggerNow = async (schedule: ScheduleItem) => {
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    setTriggeredWfId(null);
    try {
      const res = await scheduleApi.triggerSchedule(schedule.id);
      setSuccessMessage(`⚡ Đã kích hoạt chạy ngay lập tức cho '${schedule.name}'.`);
      if (res?.workflow_id) {
        setTriggeredWfId(res.workflow_id);
      }
      fetchSchedules();
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Không thể kích hoạt lịch trình.');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleDelete = async (schedule: ScheduleItem) => {
    if (!window.confirm(`Bạn có chắc muốn xóa vĩnh viễn lịch trình '${schedule.name}'?`)) {
      return;
    }
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await scheduleApi.deleteSchedule(schedule.id);
      setSuccessMessage(`Đã xóa thành công lịch trình '${schedule.name}'.`);
      fetchSchedules();
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Không thể xóa lịch trình.');
    } finally {
      setActionLoadingId(null);
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1000,
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        justifyContent: 'flex-end',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '560px',
          height: '100%',
          backgroundColor: '#0f172a',
          borderLeft: '1px solid rgba(255, 255, 255, 0.12)',
          boxShadow: '-10px 0 30px rgba(0, 0, 0, 0.8)',
          display: 'flex',
          flexDirection: 'column',
          animation: 'slideInRight 0.25s ease-out',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: '20px 24px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: 'linear-gradient(to right, rgba(99, 102, 241, 0.12), rgba(168, 85, 247, 0.06))',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '8px',
                background: 'linear-gradient(135deg, #6366f1 0%, #a855f7 100%)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Clock size={18} />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, color: '#f8fafc' }}>
                Quản Lý Lịch Trình (Schedules)
              </h3>
              <p style={{ margin: '2px 0 0 0', fontSize: '0.75rem', color: '#94a3b8' }}>
                {schedules.length} lịch trình đang được quản lý trên Temporal Server
              </p>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <button
              onClick={fetchSchedules}
              disabled={isLoading}
              title="Làm mới danh sách"
              style={{
                background: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#94a3b8',
                borderRadius: '8px',
                padding: '6px',
                cursor: 'pointer',
              }}
            >
              <RefreshCw size={16} className={isLoading ? 'animate-spin' : ''} />
            </button>
            <button
              onClick={onClose}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                padding: '6px',
              }}
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Alerts */}
        {errorMessage && (
          <div style={{ margin: '12px 20px', padding: '10px 14px', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.3)', borderRadius: '8px', color: '#f87171', fontSize: '0.82rem', display: 'flex', gap: '8px' }}>
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{errorMessage}</span>
          </div>
        )}
        {successMessage && (
          <div style={{ margin: '12px 20px', padding: '10px 14px', background: 'rgba(16, 185, 129, 0.15)', border: '1px solid rgba(16, 185, 129, 0.3)', borderRadius: '8px', color: '#34d399', fontSize: '0.82rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <CheckCircle2 size={16} style={{ flexShrink: 0 }} />
              <span>{successMessage}</span>
            </div>
            {triggeredWfId && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  navigate(`/executions/by-wf/${encodeURIComponent(triggeredWfId)}`);
                }}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  background: 'rgba(16, 185, 129, 0.25)',
                  border: '1px solid #34d399',
                  color: '#f8fafc',
                  padding: '4px 10px',
                  borderRadius: '6px',
                  fontSize: '0.75rem',
                  cursor: 'pointer',
                  fontWeight: 600,
                  flexShrink: 0,
                }}
              >
                <span>Xem tiến độ</span>
                <ArrowRight size={13} />
              </button>
            )}
          </div>
        )}

        {/* Body Content */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {isLoading ? (
            <div style={{ padding: '40px', textAlign: 'center', color: '#94a3b8' }}>
              <RefreshCw size={24} className="animate-spin" style={{ margin: '0 auto 12px auto', display: 'block' }} />
              <span>Đang đồng bộ dữ liệu từ Temporal Server...</span>
            </div>
          ) : schedules.length === 0 ? (
            <div
              style={{
                padding: '60px 20px',
                textAlign: 'center',
                borderRadius: '12px',
                border: '1px dashed rgba(255, 255, 255, 0.12)',
                background: 'rgba(255, 255, 255, 0.01)',
              }}
            >
              <Clock size={40} color="#64748b" style={{ margin: '0 auto 14px auto' }} />
              <h4 style={{ margin: 0, color: '#cbd5e1', fontSize: '1rem', fontWeight: 600 }}>Chưa có lịch trình nào</h4>
              <p style={{ margin: '6px 0 0 0', color: '#64748b', fontSize: '0.82rem' }}>
                Bấm vào nút "⏰ Hẹn giờ" ở bất kỳ kịch bản nào trong danh sách để tạo lịch trình đầu tiên.
              </p>
            </div>
          ) : (
            schedules.map((item) => {
              const isItemLoading = actionLoadingId === item.id;
              return (
                <div
                  key={item.id}
                  style={{
                    padding: '16px',
                    borderRadius: '12px',
                    backgroundColor: 'rgba(30, 41, 59, 0.6)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '12px',
                    transition: 'border-color 0.15s ease',
                  }}
                >
                  {/* Row 1: Title & Status */}
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '12px' }}>
                    <div>
                      <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#f8fafc' }}>
                        {item.name}
                      </div>
                      <div style={{ fontSize: '0.75rem', color: '#38bdf8', marginTop: '2px', fontFamily: 'monospace' }}>
                        {item.change_name ? `Change: ${item.change_name}` : item.blueprint_id}
                      </div>
                    </div>
                    <span
                      style={{
                        fontSize: '0.72rem',
                        fontWeight: 700,
                        padding: '3px 10px',
                        borderRadius: '20px',
                        background: item.is_active ? 'rgba(16, 185, 129, 0.15)' : 'rgba(234, 179, 8, 0.15)',
                        color: item.is_active ? '#34d399' : '#facc15',
                        border: item.is_active ? '1px solid rgba(16, 185, 129, 0.3)' : '1px solid rgba(234, 179, 8, 0.3)',
                      }}
                    >
                      {item.is_active ? 'Đang chạy' : 'Tạm dừng'}
                    </span>
                  </div>

                  {/* Row 2: Timing detail */}
                  <div
                    style={{
                      padding: '10px 12px',
                      borderRadius: '8px',
                      background: 'rgba(0, 0, 0, 0.25)',
                      display: 'grid',
                      gridTemplateColumns: 'repeat(2, 1fr)',
                      gap: '8px',
                      fontSize: '0.76rem',
                    }}
                  >
                    <div>
                      <span style={{ color: '#64748b', display: 'block' }}>Tần suất / Kiểu:</span>
                      <strong style={{ color: '#cbd5e1' }}>
                        {item.schedule_type === 'CRON' ? `Cron (${item.cron_expression})` : item.schedule_type === 'INTERVAL' ? `Mỗi ${item.interval_seconds}s` : 'Một lần'}
                      </strong>
                    </div>
                    <div>
                      <span style={{ color: '#64748b', display: 'block' }}>Chính sách bận máy:</span>
                      <strong style={{ color: '#cbd5e1' }}>{item.overlap_policy}</strong>
                    </div>
                    <div>
                      <span style={{ color: '#64748b', display: 'block' }}>Lần chạy gần nhất:</span>
                      <span style={{ color: item.last_run_at ? '#94a3b8' : '#64748b' }}>
                        {item.last_run_at ? new Date(item.last_run_at).toLocaleString('vi-VN') : 'Chưa chạy'}
                      </span>
                    </div>
                    <div>
                      <span style={{ color: '#64748b', display: 'block' }}>Lần chạy tiếp theo:</span>
                      <span style={{ color: item.next_run_at ? '#38bdf8' : '#64748b', fontWeight: 600 }}>
                        {item.next_run_at ? new Date(item.next_run_at).toLocaleString('vi-VN') : 'Không có'}
                      </span>
                    </div>
                  </div>

                  {/* Row 2.5: Latest Execution / Workflow */}
                  {item.latest_workflow_id && (
                    <div
                      style={{
                        padding: '8px 12px',
                        borderRadius: '8px',
                        background: 'rgba(56, 189, 248, 0.08)',
                        border: '1px solid rgba(56, 189, 248, 0.2)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '8px',
                        fontSize: '0.75rem',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                        <span style={{ color: '#38bdf8', fontWeight: 600, flexShrink: 0 }}>Lần chạy gần nhất:</span>
                        <span
                          style={{
                            fontFamily: 'monospace',
                            color: '#e2e8f0',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '220px',
                          }}
                          title={item.latest_workflow_id}
                        >
                          {item.latest_workflow_id}
                        </span>
                        {item.latest_run_status && (
                          <span
                            style={{
                              fontSize: '0.68rem',
                              fontWeight: 700,
                              padding: '1px 6px',
                              borderRadius: '4px',
                              textTransform: 'uppercase',
                              background:
                                item.latest_run_status === 'COMPLETED'
                                  ? 'rgba(16, 185, 129, 0.2)'
                                  : item.latest_run_status === 'FAILED'
                                  ? 'rgba(239, 68, 68, 0.2)'
                                  : 'rgba(56, 189, 248, 0.2)',
                              color:
                                item.latest_run_status === 'COMPLETED'
                                  ? '#34d399'
                                  : item.latest_run_status === 'FAILED'
                                  ? '#f87171'
                                  : '#38bdf8',
                              border: `1px solid ${
                                item.latest_run_status === 'COMPLETED'
                                  ? 'rgba(16, 185, 129, 0.4)'
                                  : item.latest_run_status === 'FAILED'
                                  ? 'rgba(239, 68, 68, 0.4)'
                                  : 'rgba(56, 189, 248, 0.4)'
                              }`,
                            }}
                          >
                            {item.latest_run_status}
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          onClose();
                          navigate(`/executions/by-wf/${encodeURIComponent(item.latest_workflow_id!)}`);
                        }}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '4px',
                          background: 'rgba(56, 189, 248, 0.15)',
                          border: '1px solid rgba(56, 189, 248, 0.3)',
                          color: '#38bdf8',
                          padding: '3px 8px',
                          borderRadius: '5px',
                          cursor: 'pointer',
                          fontWeight: 600,
                          fontSize: '0.72rem',
                          flexShrink: 0,
                        }}
                        title="Xem tiến độ thực thi"
                      >
                        <span>Chi tiết</span>
                        <ExternalLink size={11} />
                      </button>
                    </div>
                  )}

                  {/* Row 3: Action Buttons */}
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '8px', paddingTop: '4px' }}>
                    {/* Trigger Now */}
                    <button
                      type="button"
                      onClick={() => handleTriggerNow(item)}
                      disabled={isItemLoading}
                      title="Kích hoạt chạy ngay lập tức"
                      style={{
                        padding: '6px 12px',
                        borderRadius: '6px',
                        background: 'rgba(56, 189, 248, 0.15)',
                        border: '1px solid rgba(56, 189, 248, 0.3)',
                        color: '#38bdf8',
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        cursor: isItemLoading ? 'not-allowed' : 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                      }}
                    >
                      <Zap size={13} />
                      <span>Chạy ngay</span>
                    </button>

                    {/* Pause / Resume */}
                    <button
                      type="button"
                      onClick={() => handleToggleActive(item)}
                      disabled={isItemLoading}
                      title={item.is_active ? 'Tạm dừng lịch' : 'Kích hoạt lại lịch'}
                      style={{
                        padding: '6px 12px',
                        borderRadius: '6px',
                        background: 'rgba(255, 255, 255, 0.05)',
                        border: '1px solid rgba(255, 255, 255, 0.1)',
                        color: item.is_active ? '#facc15' : '#34d399',
                        fontSize: '0.75rem',
                        cursor: isItemLoading ? 'not-allowed' : 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                      }}
                    >
                      {item.is_active ? <Pause size={13} /> : <Play size={13} />}
                      <span>{item.is_active ? 'Tạm dừng' : 'Tiếp tục'}</span>
                    </button>

                    {/* Delete */}
                    <button
                      type="button"
                      onClick={() => handleDelete(item)}
                      disabled={isItemLoading}
                      title="Xóa lịch trình"
                      style={{
                        padding: '6px 10px',
                        borderRadius: '6px',
                        background: 'rgba(244, 63, 94, 0.1)',
                        border: '1px solid rgba(244, 63, 94, 0.25)',
                        color: '#fb7185',
                        fontSize: '0.75rem',
                        cursor: isItemLoading ? 'not-allowed' : 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                      }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
