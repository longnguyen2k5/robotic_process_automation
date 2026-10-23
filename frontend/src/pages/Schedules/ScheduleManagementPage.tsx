import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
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
  Search,
  Filter,
  Edit3,
  ChevronDown,
  ChevronUp,
  History,
  Copy,
  Check,
  Plus,
} from 'lucide-react';
import { scheduleApi } from '../../services/schedule_api';
import { executionApi } from '../../services/execution_api';
import { ScheduleItem } from '../../types/schedule';
import { PlanRunListItem } from '../../types/execution';

export const ScheduleManagementPage: React.FC = () => {
  const navigate = useNavigate();

  const [schedules, setSchedules] = useState<ScheduleItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);

  // Search & Filter
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'ACTIVE' | 'PAUSED'>('ALL');

  // Messages
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Expanded Row for viewing runs of a specific schedule
  const [expandedScheduleId, setExpandedScheduleId] = useState<string | null>(null);
  const [scheduleRuns, setScheduleRuns] = useState<Record<string, PlanRunListItem[]>>({});
  const [loadingRunsId, setLoadingRunsId] = useState<string | null>(null);
  const [copiedWfId, setCopiedWfId] = useState<string | null>(null);

  const fetchSchedules = useCallback(() => {
    setIsLoading(true);
    setErrorMessage(null);
    scheduleApi
      .listSchedules()
      .then((items) => setSchedules(items))
      .catch((err) => {
        console.error('Lỗi nạp danh sách lịch trình:', err);
        setErrorMessage('Không thể nạp danh sách lịch trình từ hệ thống.');
      })
      .finally(() => setIsLoading(false));
  }, []);

  useEffect(() => {
    fetchSchedules();
  }, [fetchSchedules]);

  // Load runs for a schedule when expanded
  const handleToggleExpandRuns = async (schedule: ScheduleItem) => {
    if (expandedScheduleId === schedule.id) {
      setExpandedScheduleId(null);
      return;
    }

    setExpandedScheduleId(schedule.id);

    // If runs already cached for this schedule, don't re-fetch immediately
    if (scheduleRuns[schedule.id]) return;

    setLoadingRunsId(schedule.id);
    try {
      const res = await executionApi.listExecutions({
        change_id: schedule.change_id || undefined,
        page_size: 20,
      });
      setScheduleRuns((prev) => ({
        ...prev,
        [schedule.id]: res.items || [],
      }));
    } catch (err) {
      console.error('Lỗi khi nạp lịch sử chạy của schedule:', err);
    } finally {
      setLoadingRunsId(null);
    }
  };

  // Toggle Active / Paused
  const handleToggleActive = async (schedule: ScheduleItem) => {
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await scheduleApi.toggleSchedule(schedule.id, !schedule.is_active);
      setSuccessMessage(
        schedule.is_active
          ? `Đã tạm dừng lịch trình "${schedule.name}".`
          : `Đã kích hoạt lại lịch trình "${schedule.name}".`
      );
      fetchSchedules();
      setTimeout(() => setSuccessMessage(null), 4000);
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Thao tác thất bại.');
    } finally {
      setActionLoadingId(null);
    }
  };

  // Trigger Now
  const handleTriggerNow = async (schedule: ScheduleItem) => {
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const res = await scheduleApi.triggerSchedule(schedule.id);
      setSuccessMessage(`Đã kích hoạt lượt chạy tức thì cho "${schedule.name}".`);
      fetchSchedules();
      // Refresh runs list if expanded
      if (expandedScheduleId === schedule.id && schedule.change_id) {
        executionApi.listExecutions({ change_id: schedule.change_id, page_size: 20 }).then((r) => {
          setScheduleRuns((prev) => ({ ...prev, [schedule.id]: r.items || [] }));
        });
      }
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Không thể kích hoạt lịch trình.');
    } finally {
      setActionLoadingId(null);
    }
  };

  // Delete Schedule
  const handleDelete = async (schedule: ScheduleItem) => {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa lịch trình "${schedule.name}" khỏi Temporal Server?`)) {
      return;
    }
    setActionLoadingId(schedule.id);
    setErrorMessage(null);
    try {
      await scheduleApi.deleteSchedule(schedule.id);
      setSuccessMessage(`Đã xóa lịch trình "${schedule.name}".`);
      fetchSchedules();
      setTimeout(() => setSuccessMessage(null), 4000);
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Lỗi khi xóa lịch trình.');
    } finally {
      setActionLoadingId(null);
    }
  };

  // Copy workflow ID
  const handleCopy = (wfId: string) => {
    navigator.clipboard.writeText(wfId);
    setCopiedWfId(wfId);
    setTimeout(() => setCopiedWfId(null), 2000);
  };

  // Filtered schedules
  const filteredSchedules = useMemo(() => {
    return schedules.filter((s) => {
      const matchesSearch =
        !searchTerm.trim() ||
        s.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        (s.change_name && s.change_name.toLowerCase().includes(searchTerm.toLowerCase())) ||
        s.blueprint_id.toLowerCase().includes(searchTerm.toLowerCase());

      const matchesStatus =
        statusFilter === 'ALL' ||
        (statusFilter === 'ACTIVE' && s.is_active) ||
        (statusFilter === 'PAUSED' && !s.is_active);

      return matchesSearch && matchesStatus;
    });
  }, [schedules, searchTerm, statusFilter]);

  // Format schedule rule description
  const formatScheduleRule = (schedule: ScheduleItem) => {
    if (schedule.schedule_type === 'CRON') {
      const cron = schedule.cron_expression || '';
      if (cron.endsWith('* * *')) {
        const parts = cron.split(' ');
        if (parts.length >= 2) {
          return `Hằng ngày lúc ${parts[1].padStart(2, '0')}:${parts[0].padStart(2, '0')}`;
        }
      }
      return `Cron: ${cron}`;
    }
    if (schedule.schedule_type === 'INTERVAL') {
      const sec = schedule.interval_seconds || 0;
      if (sec >= 3600) return `Mỗi ${(sec / 3600).toFixed(0)} giờ`;
      if (sec >= 60) return `Mỗi ${(sec / 60).toFixed(0)} phút`;
      return `Mỗi ${sec} giây`;
    }
    return 'Một lần (One-off)';
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '1.75rem' }}>Schedules</h1>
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
              {schedules.length} lịch trình Temporal
            </span>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', marginTop: '4px' }}>
            Quản lý lịch trình tự động hóa định kỳ và giám sát lịch sử các lần chạy
          </p>
        </div>

        <div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate('/dispatcher')}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 18px' }}
          >
            <Plus size={16} />
            <span>Tạo Kịch Bản Mới & Hẹn Giờ</span>
          </button>
        </div>
      </div>

      {/* Messages */}
      {successMessage && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(16, 185, 129, 0.12)',
            border: '1px solid rgba(16, 185, 129, 0.25)',
            color: '#34d399',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <CheckCircle2 size={18} />
          <span>{successMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.25)',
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

      {/* Filter & Search Toolbar */}
      <div
        className="glass-panel"
        style={{
          padding: '14px 20px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '16px',
          flexWrap: 'wrap',
        }}
      >
        {/* Search */}
        <div style={{ position: 'relative', width: '360px' }}>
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
            placeholder="Tìm theo tên lịch trình, Change hoặc Blueprint..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{ paddingLeft: '38px', height: '38px' }}
          />
        </div>

        {/* Status Filter Buttons */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginRight: '4px' }}>
            Trạng thái:
          </span>
          {(['ALL', 'ACTIVE', 'PAUSED'] as const).map((st) => (
            <button
              key={st}
              type="button"
              className="btn"
              onClick={() => setStatusFilter(st)}
              style={{
                padding: '6px 14px',
                fontSize: '0.8rem',
                background: statusFilter === st ? 'rgba(99, 102, 241, 0.2)' : 'transparent',
                borderColor: statusFilter === st ? 'var(--accent-indigo)' : 'var(--border-subtle)',
                color: statusFilter === st ? '#ffffff' : 'var(--text-secondary)',
              }}
            >
              {st === 'ALL' ? 'Tất cả' : st === 'ACTIVE' ? 'Đang hoạt động' : 'Tạm dừng'}
            </button>
          ))}
        </div>
      </div>

      {/* Schedules Table Panel */}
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
              <th style={{ padding: '14px 18px' }}>Tên Lịch Trình / Change</th>
              <th style={{ padding: '14px 18px' }}>Blueprint</th>
              <th style={{ padding: '14px 18px' }}>Tần Suất & Lần Tiếp Theo</th>
              <th style={{ padding: '14px 18px' }}>Trạng Thái</th>
              <th style={{ padding: '14px 18px' }}>Lần Chạy Gần Nhất</th>
              <th style={{ padding: '14px 18px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  Đang nạp danh sách lịch trình từ Temporal Server...
                </td>
              </tr>
            ) : filteredSchedules.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  {searchTerm || statusFilter !== 'ALL'
                    ? 'Không có lịch trình nào khớp với bộ lọc tìm kiếm.'
                    : 'Chưa có lịch trình tự động nào. Bạn có thể mở một Change để bật hẹn giờ.'}
                </td>
              </tr>
            ) : (
              filteredSchedules.map((schedule) => {
                const isExpanded = expandedScheduleId === schedule.id;
                const runs = scheduleRuns[schedule.id] || [];
                const isLoadingRuns = loadingRunsId === schedule.id;

                return (
                  <React.Fragment key={schedule.id}>
                    <tr
                      style={{
                        borderBottom: '1px solid var(--border-subtle)',
                        background: isExpanded ? 'rgba(99, 102, 241, 0.05)' : 'transparent',
                        transition: 'background 0.15s ease',
                      }}
                    >
                      {/* Name & Change link */}
                      <td style={{ padding: '14px 18px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                            {schedule.name}
                          </span>
                        </div>

                        {schedule.change_name ? (
                          <div
                            onClick={() =>
                              schedule.change_id &&
                              navigate(`/dispatcher?change_id=${schedule.change_id}`)
                            }
                            style={{
                              fontSize: '0.78rem',
                              color: 'var(--accent-indigo)',
                              marginTop: '2px',
                              cursor: 'pointer',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                            }}
                            title="Bấm để mở Change trong Dispatcher"
                          >
                            <span>Change: {schedule.change_name}</span>
                            <ExternalLink size={11} />
                          </div>
                        ) : (
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                            (Không liên kết Change)
                          </div>
                        )}
                      </td>

                      {/* Blueprint */}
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
                          {schedule.blueprint_id}
                        </code>
                      </td>

                      {/* Rule & Next Run */}
                      <td style={{ padding: '14px 18px' }}>
                        <div style={{ fontSize: '0.82rem', fontWeight: 500, color: 'var(--text-primary)' }}>
                          {formatScheduleRule(schedule)}
                        </div>
                        {schedule.next_run_at ? (
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                            Tiếp theo: {new Date(schedule.next_run_at).toLocaleString('vi-VN')}
                          </div>
                        ) : (
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                            Không có lần chạy tiếp theo
                          </div>
                        )}
                      </td>

                      {/* Status & Quick Toggle */}
                      <td style={{ padding: '14px 18px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span
                            style={{
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              padding: '2px 8px',
                              borderRadius: '4px',
                              background: schedule.is_active
                                ? 'rgba(16, 185, 129, 0.15)'
                                : 'rgba(245, 158, 11, 0.15)',
                              color: schedule.is_active ? '#34d399' : '#fbbf24',
                              border: `1px solid ${
                                schedule.is_active
                                  ? 'rgba(16, 185, 129, 0.3)'
                                  : 'rgba(245, 158, 11, 0.3)'
                              }`,
                            }}
                          >
                            {schedule.is_active ? 'ACTIVE' : 'PAUSED'}
                          </span>

                          <button
                            type="button"
                            onClick={() => handleToggleActive(schedule)}
                            disabled={actionLoadingId === schedule.id}
                            title={schedule.is_active ? 'Tạm dừng lịch' : 'Kích hoạt lịch'}
                            style={{
                              background: 'transparent',
                              border: 'none',
                              cursor: 'pointer',
                              color: schedule.is_active ? '#fbbf24' : '#34d399',
                              display: 'flex',
                              alignItems: 'center',
                              padding: '2px',
                            }}
                          >
                            {schedule.is_active ? <Pause size={14} /> : <Play size={14} />}
                          </button>
                        </div>
                      </td>

                      {/* Last Run Info */}
                      <td style={{ padding: '14px 18px' }}>
                        {schedule.latest_workflow_id ? (
                          <div
                            onClick={() =>
                              navigate(`/executions/by-wf/${schedule.latest_workflow_id}`)
                            }
                            style={{
                              cursor: 'pointer',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '6px',
                            }}
                            title="Bấm để xem chi tiết lượt chạy"
                          >
                            <span
                              style={{
                                fontSize: '0.72rem',
                                fontWeight: 700,
                                padding: '2px 8px',
                                borderRadius: '4px',
                                background:
                                  schedule.latest_run_status === 'SUCCESS' ||
                                  schedule.latest_run_status === 'COMPLETED' ||
                                  schedule.latest_run_status === 'SUCCESS_VIA_FALLBACK'
                                    ? 'rgba(16, 185, 129, 0.15)'
                                    : schedule.latest_run_status === 'RUNNING'
                                      ? 'rgba(6, 182, 212, 0.15)'
                                      : 'rgba(244, 63, 94, 0.15)',
                                color:
                                  schedule.latest_run_status === 'SUCCESS' ||
                                  schedule.latest_run_status === 'COMPLETED' ||
                                  schedule.latest_run_status === 'SUCCESS_VIA_FALLBACK'
                                    ? '#34d399'
                                    : schedule.latest_run_status === 'RUNNING'
                                      ? '#38bdf8'
                                      : '#fb7185',
                              }}
                            >
                              {schedule.latest_run_status || 'CHƯA RÕ'}
                            </span>
                            <ExternalLink size={12} color="var(--text-muted)" />
                          </div>
                        ) : (
                          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Chưa chạy</span>
                        )}
                        {schedule.last_run_at && (
                          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                            {new Date(schedule.last_run_at).toLocaleTimeString('vi-VN')}
                          </div>
                        )}
                      </td>

                      {/* Actions */}
                      <td style={{ padding: '14px 18px', textAlign: 'right' }}>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '8px' }}>
                          {/* Trigger Now */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => handleTriggerNow(schedule)}
                            disabled={actionLoadingId === schedule.id}
                            title="Kích hoạt chạy ngay một lượt thực thi"
                            style={{
                              padding: '6px 10px',
                              fontSize: '0.75rem',
                              color: 'var(--accent-cyan)',
                              borderColor: 'rgba(6, 182, 212, 0.35)',
                              background: 'rgba(6, 182, 212, 0.05)',
                            }}
                          >
                            <Zap size={13} />
                            <span>Chạy ngay</span>
                          </button>

                          {/* Toggle Runs History Drawer */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => handleToggleExpandRuns(schedule)}
                            style={{
                              padding: '6px 10px',
                              fontSize: '0.75rem',
                              background: isExpanded ? 'rgba(99, 102, 241, 0.2)' : 'transparent',
                              borderColor: isExpanded ? 'var(--accent-indigo)' : 'var(--border-subtle)',
                            }}
                            title="Xem lịch sử các lần chạy của lịch trình này"
                          >
                            <History size={13} />
                            <span>Lịch sử</span>
                            {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                          </button>

                          {/* Edit in Dispatcher */}
                          {schedule.change_id && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              onClick={() => navigate(`/dispatcher?change_id=${schedule.change_id}`)}
                              title="Mở cấu hình trong Dispatcher để sửa tham số hoặc lịch"
                              style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                            >
                              <Edit3 size={12} />
                              <span>Sửa</span>
                            </button>
                          )}

                          {/* Delete */}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => handleDelete(schedule)}
                            disabled={actionLoadingId === schedule.id}
                            title="Xóa lịch trình khỏi Temporal"
                            style={{ padding: '6px 8px', color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>

                    {/* Sub-panel: History of Runs for this Schedule */}
                    {isExpanded && (
                      <tr>
                        <td
                          colSpan={6}
                          style={{
                            padding: '16px 24px',
                            background: 'rgba(0,0,0,0.25)',
                            borderBottom: '1px solid var(--border-subtle)',
                          }}
                        >
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                              <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                                Lịch sử các lần thực thi của lịch trình ({runs.length} lượt gần nhất):
                              </div>
                              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                                Temporal Schedule ID: <code>{schedule.temporal_schedule_id}</code>
                              </span>
                            </div>

                            {isLoadingRuns ? (
                              <div style={{ padding: '16px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                                <RefreshCw size={14} className="animate-spin" style={{ display: 'inline', marginRight: '6px' }} />
                                Đang tải danh sách các lượt chạy...
                              </div>
                            ) : runs.length === 0 ? (
                              <div style={{ padding: '14px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.8rem', fontStyle: 'italic' }}>
                                Chưa có lượt thực thi nào được ghi nhận cho lịch trình này.
                              </div>
                            ) : (
                              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                                {runs.map((run) => (
                                  <div
                                    key={run.id}
                                    style={{
                                      display: 'flex',
                                      alignItems: 'center',
                                      justifyContent: 'space-between',
                                      padding: '8px 12px',
                                      borderRadius: 'var(--radius-sm)',
                                      background: 'rgba(255,255,255,0.02)',
                                      border: '1px solid var(--border-subtle)',
                                      fontSize: '0.8rem',
                                    }}
                                  >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                                      <span
                                        style={{
                                          fontSize: '0.68rem',
                                          fontWeight: 700,
                                          padding: '2px 6px',
                                          borderRadius: '3px',
                                          background:
                                            run.status === 'SUCCESS' || run.status === 'COMPLETED'
                                              ? 'rgba(16, 185, 129, 0.15)'
                                              : run.status === 'RUNNING'
                                                ? 'rgba(6, 182, 212, 0.15)'
                                                : 'rgba(244, 63, 94, 0.15)',
                                          color:
                                            run.status === 'SUCCESS' || run.status === 'COMPLETED'
                                              ? '#34d399'
                                              : run.status === 'RUNNING'
                                                ? '#38bdf8'
                                                : '#fb7185',
                                        }}
                                      >
                                        {run.status}
                                      </span>

                                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                        <code style={{ color: 'var(--accent-cyan)', fontSize: '0.78rem' }}>
                                          {run.workflow_id}
                                        </code>
                                        <button
                                          type="button"
                                          onClick={() => handleCopy(run.workflow_id)}
                                          style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: copiedWfId === run.workflow_id ? '#34d399' : 'var(--text-muted)' }}
                                          title="Sao chép Workflow ID"
                                        >
                                          {copiedWfId === run.workflow_id ? <Check size={12} /> : <Copy size={12} />}
                                        </button>
                                      </div>

                                      {run.run_name && (
                                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                                          ({run.run_name})
                                        </span>
                                      )}
                                    </div>

                                    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                                      <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                                        {new Date(run.started_at).toLocaleString('vi-VN')}
                                      </span>

                                      {run.total_duration_ms > 0 && (
                                        <span style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                                          {(run.total_duration_ms / 1000).toFixed(2)}s
                                        </span>
                                      )}

                                      <button
                                        type="button"
                                        className="btn btn-secondary"
                                        onClick={() => navigate(`/executions/by-wf/${run.workflow_id}`)}
                                        style={{ padding: '3px 8px', fontSize: '0.72rem', display: 'flex', alignItems: 'center', gap: '4px' }}
                                      >
                                        <span>Chi tiết</span>
                                        <ExternalLink size={11} />
                                      </button>
                                    </div>
                                  </div>
                                ))}
                              </div>
                            )}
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
    </div>
  );
};
