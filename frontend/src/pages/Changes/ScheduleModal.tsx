import React, { useState, useEffect } from 'react';
import {
  X,
  Clock,
  Calendar,
  Layers,
  AlertCircle,
  CheckCircle,
  HelpCircle,
  Play,
  RotateCw,
  Loader2,
} from 'lucide-react';
import { ChangeItem } from '../../types/change';
import { scheduleApi } from '../../services/schedule_api';
import { CreateSchedulePayload, OverlapPolicy, ScheduleType } from '../../types/schedule';

interface ScheduleModalProps {
  change: ChangeItem | null;
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export const ScheduleModal: React.FC<ScheduleModalProps> = ({
  change,
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [name, setName] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [presetType, setPresetType] = useState<'daily' | 'interval' | 'custom_cron' | 'one_off'>('daily');
  
  // Daily settings
  const [dailyTime, setDailyTime] = useState<string>('08:00');
  
  // Interval settings
  const [intervalAmount, setIntervalAmount] = useState<number>(30);
  const [intervalUnit, setIntervalUnit] = useState<'seconds' | 'minutes' | 'hours'>('minutes');
  const [intervalOption, setIntervalOption] = useState<number>(1800); // in seconds
  
  // Custom Cron
  const [cronExpr, setCronExpr] = useState<string>('0 8 * * *');
  
  // One-off
  const [oneOffTime, setOneOffTime] = useState<string>('');
  
  // Overlap policy
  const [overlapPolicy, setOverlapPolicy] = useState<OverlapPolicy>('BUFFER_ONE');
  const [isActive, setIsActive] = useState<boolean>(true);

  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !change) return;

    setName(`Lịch chạy: ${change.name}`);
    setDescription(`Hẹn giờ tự động cho kịch bản ${change.name}`);
    setPresetType('daily');
    setDailyTime('08:00');
    setIntervalOption(3600);
    setCronExpr('0 8 * * *');
    
    // Set default one-off time to 1 hour from now
    const now = new Date();
    now.setHours(now.getHours() + 1);
    now.setMinutes(0);
    const tzOffset = now.getTimezoneOffset() * 60000;
    const localISOTime = new Date(now.getTime() - tzOffset).toISOString().slice(0, 16);
    setOneOffTime(localISOTime);

    setOverlapPolicy('BUFFER_ONE');
    setIsActive(true);
    setErrorMessage(null);
  }, [isOpen, change]);

  if (!isOpen || !change) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setErrorMessage('Vui lòng nhập tên lịch trình.');
      return;
    }

    let scheduleType: ScheduleType = 'CRON';
    let computedCron: string | undefined = undefined;
    let computedInterval: number | undefined = undefined;
    let computedOneOff: string | undefined = undefined;

    if (presetType === 'daily') {
      scheduleType = 'CRON';
      const [hour, minute] = dailyTime.split(':');
      computedCron = `${parseInt(minute, 10)} ${parseInt(hour, 10)} * * *`;
    } else if (presetType === 'interval') {
      scheduleType = 'INTERVAL';
      computedInterval = intervalOption;
    } else if (presetType === 'custom_cron') {
      scheduleType = 'CRON';
      if (!cronExpr.trim()) {
        setErrorMessage('Vui lòng nhập biểu thức Cron hợp lệ.');
        return;
      }
      computedCron = cronExpr.trim();
    } else if (presetType === 'one_off') {
      scheduleType = 'ONE_OFF';
      if (!oneOffTime) {
        setErrorMessage('Vui lòng chọn thời gian hẹn giờ cụ thể.');
        return;
      }
      computedOneOff = new Date(oneOffTime).toISOString();
    }

    const payload: CreateSchedulePayload = {
      name: name.trim(),
      description: description.trim() || undefined,
      blueprint_id: change.blueprint_id,
      change_id: change.id,
      inputs: change.inputs || {},
      options_override: change.options_override || undefined,
      schedule_type: scheduleType,
      cron_expression: computedCron,
      interval_seconds: computedInterval,
      one_off_target_time: computedOneOff,
      overlap_policy: overlapPolicy,
      is_active: isActive,
    };

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      await scheduleApi.createSchedule(payload);
      onSuccess();
      onClose();
    } catch (err: any) {
      console.error('Lỗi khi tạo lịch trình:', err);
      const detail = err.response?.data?.detail || err.message || 'Không thể tạo lịch trình.';
      setErrorMessage(detail);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1000,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        backdropFilter: 'blur(8px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '20px',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '650px',
          maxHeight: '90vh',
          backgroundColor: '#0f172a',
          borderRadius: '16px',
          border: '1px solid rgba(255, 255, 255, 0.12)',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7), 0 0 30px rgba(99, 102, 241, 0.15)',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          animation: 'scaleUp 0.2s ease-out',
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
            background: 'linear-gradient(to right, rgba(99, 102, 241, 0.1), rgba(168, 85, 247, 0.05))',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div
              style={{
                width: '40px',
                height: '40px',
                borderRadius: '10px',
                background: 'linear-gradient(135deg, #6366f1 0%, #a855f7 100%)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
                boxShadow: '0 4px 12px rgba(99, 102, 241, 0.4)',
              }}
            >
              <Clock size={20} />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 600, color: '#f8fafc' }}>
                Hẹn Giờ Chạy Kịch Bản (Temporal Schedule)
              </h3>
              <p style={{ margin: '2px 0 0 0', fontSize: '0.8rem', color: '#94a3b8' }}>
                Lập lịch thực thi chuẩn xác phân tán trên Temporal Server
              </p>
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
              borderRadius: '8px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <div
            style={{
              padding: '24px',
              overflowY: 'auto',
              maxHeight: 'calc(90vh - 150px)',
              display: 'flex',
              flexDirection: 'column',
              gap: '20px',
            }}
          >
            {/* Error Banner */}
            {errorMessage && (
              <div
                style={{
                  padding: '12px 16px',
                  borderRadius: '10px',
                  background: 'rgba(239, 68, 68, 0.15)',
                  border: '1px solid rgba(239, 68, 68, 0.3)',
                  color: '#f87171',
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '10px',
                }}
              >
                <AlertCircle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
                <span>{errorMessage}</span>
              </div>
            )}

            {/* Target Info */}
            <div
              style={{
                padding: '12px 16px',
                borderRadius: '10px',
                background: 'rgba(255, 255, 255, 0.03)',
                border: '1px solid rgba(255, 255, 255, 0.06)',
                display: 'flex',
                flexDirection: 'column',
                gap: '6px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.85rem' }}>
                <span style={{ color: '#94a3b8' }}>Kịch bản:</span>
                <strong style={{ color: '#38bdf8' }}>{change.name}</strong>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.75rem', fontFamily: 'monospace' }}>
                <span style={{ color: '#64748b' }}>Blueprint:</span>
                <span style={{ color: '#cbd5e1' }}>{change.blueprint_id}</span>
              </div>
            </div>

            {/* Schedule Name */}
            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, color: '#e2e8f0', marginBottom: '8px' }}>
                Tên lịch trình <span style={{ color: '#f43f5e' }}>*</span>
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                style={{
                  width: '100%',
                  padding: '10px 14px',
                  borderRadius: '8px',
                  background: 'rgba(15, 23, 42, 0.6)',
                  border: '1px solid rgba(255, 255, 255, 0.15)',
                  color: '#f8fafc',
                  fontSize: '0.9rem',
                  outline: 'none',
                }}
                placeholder="VD: Quét dữ liệu mỗi sáng 8h"
                required
              />
            </div>

            {/* Type Selector (Tabs) */}
            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, color: '#e2e8f0', marginBottom: '10px' }}>
                Kiểu lịch trình
              </label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '8px' }}>
                {[
                  { id: 'daily', label: 'Hàng ngày', desc: 'Giờ cố định' },
                  { id: 'interval', label: 'Chu kỳ', desc: 'Mỗi X phút/tiếng' },
                  { id: 'custom_cron', label: 'Cron', desc: 'Tùy chỉnh cao cấp' },
                  { id: 'one_off', label: 'Một lần', desc: 'Ngày giờ cụ thể' },
                ].map((tab) => {
                  const selected = presetType === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setPresetType(tab.id as any)}
                      style={{
                        padding: '10px 8px',
                        borderRadius: '8px',
                        background: selected ? 'rgba(99, 102, 241, 0.2)' : 'rgba(255, 255, 255, 0.03)',
                        border: selected ? '1px solid #6366f1' : '1px solid rgba(255, 255, 255, 0.06)',
                        color: selected ? '#c7d2fe' : '#94a3b8',
                        cursor: 'pointer',
                        textAlign: 'center',
                        transition: 'all 0.15s ease',
                      }}
                    >
                      <div style={{ fontSize: '0.82rem', fontWeight: 600 }}>{tab.label}</div>
                      <div style={{ fontSize: '0.68rem', color: selected ? '#a5b4fc' : '#64748b', marginTop: '2px' }}>
                        {tab.desc}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Preset Content */}
            <div
              style={{
                padding: '16px',
                borderRadius: '10px',
                background: 'rgba(0, 0, 0, 0.25)',
                border: '1px solid rgba(255, 255, 255, 0.08)',
              }}
            >
              {presetType === 'daily' && (
                <div>
                  <label style={{ display: 'block', fontSize: '0.82rem', color: '#94a3b8', marginBottom: '8px' }}>
                    Chạy hàng ngày vào lúc:
                  </label>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <input
                      type="time"
                      value={dailyTime}
                      onChange={(e) => setDailyTime(e.target.value)}
                      style={{
                        padding: '10px 14px',
                        borderRadius: '8px',
                        background: 'rgba(15, 23, 42, 0.8)',
                        border: '1px solid rgba(255, 255, 255, 0.2)',
                        color: '#f8fafc',
                        fontSize: '1rem',
                        fontWeight: 600,
                        outline: 'none',
                        cursor: 'pointer',
                      }}
                    />
                    <span style={{ fontSize: '0.8rem', color: '#64748b' }}>
                      (Tương ứng Cron: <code>{dailyTime.split(':')[1]} {dailyTime.split(':')[0]} * * *</code>)
                    </span>
                  </div>
                </div>
              )}

              {presetType === 'interval' && (
                <div>
                  <label style={{ display: 'block', fontSize: '0.82rem', color: '#94a3b8', marginBottom: '8px' }}>
                    Lặp lại sau mỗi:
                  </label>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <input
                      type="number"
                      min={1}
                      value={intervalAmount}
                      onChange={(e) => {
                        const val = Math.max(1, parseInt(e.target.value, 10) || 1);
                        setIntervalAmount(val);
                        const mult = intervalUnit === 'hours' ? 3600 : intervalUnit === 'minutes' ? 60 : 1;
                        setIntervalOption(val * mult);
                      }}
                      style={{
                        width: '90px',
                        padding: '8px 12px',
                        borderRadius: '8px',
                        background: 'rgba(15, 23, 42, 0.8)',
                        border: '1px solid rgba(255, 255, 255, 0.2)',
                        color: '#f8fafc',
                        fontSize: '0.9rem',
                        fontWeight: 600,
                        textAlign: 'center',
                        outline: 'none',
                      }}
                    />
                    <select
                      value={intervalUnit}
                      onChange={(e) => {
                        const u = e.target.value as 'seconds' | 'minutes' | 'hours';
                        setIntervalUnit(u);
                        const mult = u === 'hours' ? 3600 : u === 'minutes' ? 60 : 1;
                        setIntervalOption(intervalAmount * mult);
                      }}
                      style={{
                        padding: '8px 12px',
                        borderRadius: '8px',
                        background: 'rgba(15, 23, 42, 0.8)',
                        border: '1px solid rgba(255, 255, 255, 0.2)',
                        color: '#f8fafc',
                        fontSize: '0.85rem',
                        outline: 'none',
                        cursor: 'pointer',
                      }}
                    >
                      <option value="minutes">Phút</option>
                      <option value="hours">Giờ</option>
                      <option value="seconds">Giây</option>
                    </select>

                    <div style={{ display: 'flex', gap: '6px', marginLeft: '6px' }}>
                      {[
                        { label: '15p', amount: 15, unit: 'minutes' as const },
                        { label: '30p', amount: 30, unit: 'minutes' as const },
                        { label: '1h', amount: 1, unit: 'hours' as const },
                        { label: '2h', amount: 2, unit: 'hours' as const },
                      ].map((quick) => (
                        <button
                          key={quick.label}
                          type="button"
                          onClick={() => {
                            setIntervalAmount(quick.amount);
                            setIntervalUnit(quick.unit);
                            const mult = quick.unit === 'hours' ? 3600 : 60;
                            setIntervalOption(quick.amount * mult);
                          }}
                          style={{
                            padding: '4px 10px',
                            borderRadius: '6px',
                            background: 'rgba(255, 255, 255, 0.05)',
                            border: '1px solid rgba(255, 255, 255, 0.1)',
                            color: '#94a3b8',
                            fontSize: '0.75rem',
                            cursor: 'pointer',
                          }}
                        >
                          {quick.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  <span style={{ display: 'block', marginTop: '6px', fontSize: '0.75rem', color: '#64748b' }}>
                    (Tổng cộng: {intervalOption} giây trên Temporal)
                  </span>
                </div>
              )}

              {presetType === 'custom_cron' && (
                <div>
                  <label style={{ display: 'block', fontSize: '0.82rem', color: '#94a3b8', marginBottom: '8px' }}>
                    Biểu thức Cron tiêu chuẩn (Phút Giờ Ngày Tháng Thứ):
                  </label>
                  <input
                    type="text"
                    value={cronExpr}
                    onChange={(e) => setCronExpr(e.target.value)}
                    style={{
                      width: '100%',
                      padding: '10px 14px',
                      borderRadius: '8px',
                      background: 'rgba(15, 23, 42, 0.8)',
                      border: '1px solid rgba(255, 255, 255, 0.2)',
                      color: '#34d399',
                      fontFamily: 'monospace',
                      fontSize: '0.95rem',
                      outline: 'none',
                    }}
                    placeholder="0 8 * * *"
                  />
                  <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
                    {[
                      { label: '2h sáng hàng ngày (Reboot/Bảo trì)', cron: '0 2 * * *' },
                      { label: '8h sáng thứ 2 đến thứ 6', cron: '0 8 * * 1-5' },
                      { label: 'Mỗi 30 phút', cron: '*/30 * * * *' },
                    ].map((quick) => (
                      <button
                        key={quick.cron}
                        type="button"
                        onClick={() => setCronExpr(quick.cron)}
                        style={{
                          fontSize: '0.72rem',
                          padding: '4px 8px',
                          borderRadius: '4px',
                          background: 'rgba(255,255,255,0.05)',
                          border: '1px solid rgba(255,255,255,0.1)',
                          color: '#94a3b8',
                          cursor: 'pointer',
                        }}
                      >
                        {quick.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {presetType === 'one_off' && (
                <div>
                  <label style={{ display: 'block', fontSize: '0.82rem', color: '#94a3b8', marginBottom: '8px' }}>
                    Chọn thời điểm kích hoạt duy nhất một lần:
                  </label>
                  <input
                    type="datetime-local"
                    value={oneOffTime}
                    onChange={(e) => setOneOffTime(e.target.value)}
                    style={{
                      padding: '10px 14px',
                      borderRadius: '8px',
                      background: 'rgba(15, 23, 42, 0.8)',
                      border: '1px solid rgba(255, 255, 255, 0.2)',
                      color: '#f8fafc',
                      fontSize: '0.95rem',
                      outline: 'none',
                      cursor: 'pointer',
                    }}
                  />
                </div>
              )}
            </div>

            {/* Overlap Policy Section */}
            <div>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, color: '#e2e8f0', marginBottom: '8px' }}>
                Chính sách khi máy đang bận (Overlap Policy)
              </label>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '10px',
                    padding: '12px 14px',
                    borderRadius: '8px',
                    background: overlapPolicy === 'BUFFER_ONE' ? 'rgba(99, 102, 241, 0.12)' : 'rgba(255, 255, 255, 0.02)',
                    border: overlapPolicy === 'BUFFER_ONE' ? '1px solid rgba(99, 102, 241, 0.4)' : '1px solid rgba(255, 255, 255, 0.06)',
                    cursor: 'pointer',
                  }}
                >
                  <input
                    type="radio"
                    name="overlap"
                    checked={overlapPolicy === 'BUFFER_ONE'}
                    onChange={() => setOverlapPolicy('BUFFER_ONE')}
                    style={{ marginTop: '3px' }}
                  />
                  <div>
                    <div style={{ fontSize: '0.85rem', fontWeight: 600, color: '#f8fafc' }}>
                      Xếp hàng chờ máy (BUFFER_ONE) - Khuyến nghị cho RPA
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: '2px' }}>
                      Nếu máy đang chạy kịch bản khác, kịch bản này sẽ tự động chờ trong queue cho tới khi máy rảnh rồi chạy tiếp ngay lập tức.
                    </div>
                  </div>
                </label>

                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '10px',
                    padding: '12px 14px',
                    borderRadius: '8px',
                    background: overlapPolicy === 'SKIP' ? 'rgba(99, 102, 241, 0.12)' : 'rgba(255, 255, 255, 0.02)',
                    border: overlapPolicy === 'SKIP' ? '1px solid rgba(99, 102, 241, 0.4)' : '1px solid rgba(255, 255, 255, 0.06)',
                    cursor: 'pointer',
                  }}
                >
                  <input
                    type="radio"
                    name="overlap"
                    checked={overlapPolicy === 'SKIP'}
                    onChange={() => setOverlapPolicy('SKIP')}
                    style={{ marginTop: '3px' }}
                  />
                  <div>
                    <div style={{ fontSize: '0.85rem', fontWeight: 600, color: '#f8fafc' }}>
                      Bỏ qua lần hẹn này (SKIP) - Thích hợp cho kịch bản quét định kỳ
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: '2px' }}>
                      Nếu máy đang bận, hủy lần chạy này để tránh dồn ứ hàng đợi, đợi đến chu kỳ hẹn tiếp theo.
                    </div>
                  </div>
                </label>
              </div>
            </div>

            {/* Active Toggle */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <input
                type="checkbox"
                id="is_active_check"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                style={{ width: '16px', height: '16px', accentColor: '#6366f1', cursor: 'pointer' }}
              />
              <label htmlFor="is_active_check" style={{ fontSize: '0.85rem', color: '#e2e8f0', cursor: 'pointer' }}>
                Kích hoạt ngay lịch trình sau khi lưu
              </label>
            </div>
          </div>

          {/* Footer */}
          <div
            style={{
              padding: '16px 24px',
              borderTop: '1px solid rgba(255, 255, 255, 0.08)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              gap: '12px',
              background: '#0b1120',
            }}
          >
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              style={{
                padding: '10px 18px',
                borderRadius: '8px',
                background: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#cbd5e1',
                fontSize: '0.88rem',
                cursor: 'pointer',
              }}
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              style={{
                padding: '10px 22px',
                borderRadius: '8px',
                background: 'linear-gradient(135deg, #6366f1 0%, #a855f7 100%)',
                border: 'none',
                color: '#fff',
                fontSize: '0.88rem',
                fontWeight: 600,
                cursor: isSubmitting ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                boxShadow: '0 4px 14px rgba(99, 102, 241, 0.4)',
              }}
            >
              {isSubmitting ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  <span>Đang khởi tạo trên Temporal...</span>
                </>
              ) : (
                <>
                  <Clock size={16} />
                  <span>Lưu Lịch Trình</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
