import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams, useLocation } from 'react-router-dom';
import {
  Play,
  Layers,
  ArrowLeft,
  CheckCircle,
  AlertCircle,
  Clock,
  Send,
  ExternalLink,
  RefreshCw,
  ChevronDown,
  ChevronRight,
  Copy,
  Check,
  Calendar,
  Save,
  Sliders,
  XCircle,
  Zap,
} from 'lucide-react';
import { compilerApi } from '../../services/compiler_api';
import { changeApi } from '../../services/change_api';
import { executionApi } from '../../services/execution_api';
import { scheduleApi } from '../../services/schedule_api';
import { BlueprintListItem, FormFieldDefinition } from '../../types/compiler';
import { ChangeItem } from '../../types/change';
import { PlanRunDetail, ActionResult } from '../../types/execution';
import { ScheduleItem, ScheduleType, OverlapPolicy } from '../../types/schedule';

export const BlueprintDispatcherPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();

  // Change Context
  const changeIdParam = searchParams.get('change_id');
  const [currentChangeId, setCurrentChangeId] = useState<string | null>(changeIdParam);
  const [changeMeta, setChangeMeta] = useState<ChangeItem | null>(null);
  const [isLoadingChange, setIsLoadingChange] = useState<boolean>(Boolean(changeIdParam));

  // Mode check
  const isReadOnly = Boolean(location.state?.readOnly);

  // Blueprints & Form schema
  const [blueprints, setBlueprints] = useState<BlueprintListItem[]>([]);
  const [selectedBlueprintId, setSelectedBlueprintId] = useState<string>('');
  const [formFields, setFormFields] = useState<FormFieldDefinition[]>([]);
  const [inputValues, setInputValues] = useState<Record<string, any>>({});
  const [runName, setRunName] = useState<string>('');
  const [changeName, setChangeName] = useState<string>('');
  const [changeDescription, setChangeDescription] = useState<string>('');

  // Schedule Integration States (Lịch trình tự động)
  const [isScheduleEnabled, setIsScheduleEnabled] = useState<boolean>(false);
  const [existingSchedule, setExistingSchedule] = useState<ScheduleItem | null>(null);
  const [schedulePresetType, setSchedulePresetType] = useState<'daily' | 'interval' | 'custom_cron'>('daily');
  const [dailyTime, setDailyTime] = useState<string>('08:00');
  const [intervalAmount, setIntervalAmount] = useState<number>(30);
  const [intervalUnit, setIntervalUnit] = useState<'seconds' | 'minutes' | 'hours'>('minutes');
  const [intervalSeconds, setIntervalSeconds] = useState<number>(1800);
  const [cronExpression, setCronExpression] = useState<string>('0 8 * * *');
  const [isScheduleActive, setIsScheduleActive] = useState<boolean>(true);
  const [overlapPolicy, setOverlapPolicy] = useState<OverlapPolicy>('BUFFER_ONE');

  // Loading states
  const [isLoadingBlueprints, setIsLoadingBlueprints] = useState<boolean>(true);
  const [isInspecting, setIsInspecting] = useState<boolean>(false);
  const [isSavingChange, setIsSavingChange] = useState<boolean>(false);
  const [isDispatching, setIsDispatching] = useState<boolean>(false);

  // Success / Error alerts
  const [saveSuccessMessage, setSaveSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // In-place Execution Monitor states
  const [activeWorkflowId, setActiveWorkflowId] = useState<string | null>(null);
  const [isDryRunMode, setIsDryRunMode] = useState<boolean>(false);
  const [activeExecution, setActiveExecution] = useState<PlanRunDetail | null>(null);
  const [isPollingExecution, setIsPollingExecution] = useState<boolean>(false);
  const [expandedActionIds, setExpandedActionIds] = useState<Record<string, boolean>>({});
  const [copiedWfId, setCopiedWfId] = useState<boolean>(false);

  const monitorRef = useRef<HTMLDivElement>(null);

  // 1. Load available blueprints
  useEffect(() => {
    compilerApi
      .listBlueprints()
      .then((list) => {
        setBlueprints(list);
        if (!changeIdParam && list.length > 0 && !selectedBlueprintId) {
          setSelectedBlueprintId(list[0].blueprint_id);
        }
      })
      .catch((err) => setErrorMessage(err.message))
      .finally(() => setIsLoadingBlueprints(false));
  }, [changeIdParam]);

  // 2. Load Change details & linked Schedule if change_id query param is present
  useEffect(() => {
    if (!currentChangeId) {
      setIsLoadingChange(false);
      return;
    }

    setIsLoadingChange(true);
    setErrorMessage(null);

    // Nạp chi tiết Change
    changeApi
      .getChange(currentChangeId)
      .then((change) => {
        setChangeMeta(change);
        setSelectedBlueprintId(change.blueprint_id);
        setChangeName(change.name);
        setChangeDescription(change.description || '');
        setInputValues(change.inputs || {});
        setRunName(`${change.name} - ${new Date().toLocaleTimeString('vi-VN')}`);
      })
      .catch((err) => {
        setErrorMessage(`Không tìm thấy Change: ${err.message}`);
      })
      .finally(() => setIsLoadingChange(false));

    // Nạp lịch trình (Schedule) liên kết với Change này nếu có
    scheduleApi
      .listSchedules({ change_id: currentChangeId })
      .then((schedules) => {
        if (schedules && schedules.length > 0) {
          const sched = schedules[0];
          setExistingSchedule(sched);
          setIsScheduleEnabled(true);
          setIsScheduleActive(sched.is_active);
          if (sched.schedule_type === 'INTERVAL' && sched.interval_seconds) {
            setSchedulePresetType('interval');
            const sec = sched.interval_seconds;
            setIntervalSeconds(sec);
            if (sec % 3600 === 0) {
              setIntervalAmount(sec / 3600);
              setIntervalUnit('hours');
            } else if (sec % 60 === 0) {
              setIntervalAmount(sec / 60);
              setIntervalUnit('minutes');
            } else {
              setIntervalAmount(sec);
              setIntervalUnit('seconds');
            }
          } else if (sched.cron_expression) {
            if (sched.cron_expression.endsWith('* * *')) {
              setSchedulePresetType('daily');
              const parts = sched.cron_expression.split(' ');
              if (parts.length >= 2) {
                const m = parts[0].padStart(2, '0');
                const h = parts[1].padStart(2, '0');
                setDailyTime(`${h}:${m}`);
              }
            } else {
              setSchedulePresetType('custom_cron');
              setCronExpression(sched.cron_expression);
            }
          }
          setOverlapPolicy(sched.overlap_policy || 'BUFFER_ONE');
        } else {
          setExistingSchedule(null);
          setIsScheduleEnabled(false);
        }
      })
      .catch((e) => console.error('Lỗi nạp schedule của Change:', e));
  }, [currentChangeId]);

  // 3. Inspect blueprint schema when selectedBlueprintId changes
  useEffect(() => {
    if (!selectedBlueprintId) return;

    setIsInspecting(true);
    setErrorMessage(null);

    compilerApi
      .inspectBlueprint(selectedBlueprintId)
      .then((res) => {
        setFormFields(res.form_fields || []);
        // Initialize fields if not already populated from change
        setInputValues((prev) => {
          const updated = { ...prev };
          (res.form_fields || []).forEach((f) => {
            if (updated[f.name] === undefined || updated[f.name] === null) {
              updated[f.name] = '';
            }
          });
          return updated;
        });

        if (!currentChangeId) {
          const baseName =
            selectedBlueprintId.split('/').pop()?.replace('.yaml', '') || 'Scenario';
          setRunName(`Run ${baseName} - ${new Date().toLocaleTimeString('vi-VN')}`);
          setChangeName(`Kịch bản ${baseName}`);
          setChangeDescription('');
        }
      })
      .catch((err) => {
        setErrorMessage(`Lỗi phân tích Blueprint: ${err.message}`);
        setFormFields([]);
      })
      .finally(() => setIsInspecting(false));
  }, [selectedBlueprintId, currentChangeId]);

  // 4. In-Place Monitor Polling
  useEffect(() => {
    if (!activeWorkflowId) return;

    setIsPollingExecution(true);
    let isSubscribed = true;

    const fetchDetail = async () => {
      try {
        const detail = await executionApi.getExecutionDetail(activeWorkflowId);
        if (!isSubscribed) return;
        setActiveExecution(detail);

        const terminalStatuses = ['COMPLETED', 'SUCCESS', 'FAILED', 'TERMINATED', 'CANCELLED'];
        if (terminalStatuses.includes(detail.status)) {
          setIsPollingExecution(false);
          clearInterval(pollInterval);
        }
      } catch (err) {
        console.error('Lỗi nạp trạng thái thực thi:', err);
      }
    };

    fetchDetail();
    const pollInterval = setInterval(fetchDetail, 2000);

    return () => {
      isSubscribed = false;
      clearInterval(pollInterval);
    };
  }, [activeWorkflowId]);

  // Copy Workflow ID
  const handleCopyWfId = () => {
    if (!activeWorkflowId) return;
    navigator.clipboard.writeText(activeWorkflowId);
    setCopiedWfId(true);
    setTimeout(() => setCopiedWfId(false), 2000);
  };

  const toggleActionExpand = (actionId: string) => {
    setExpandedActionIds((prev) => ({
      ...prev,
      [actionId]: !prev[actionId],
    }));
  };

  const handleInputChange = (fieldName: string, value: any) => {
    setInputValues((prev) => ({ ...prev, [fieldName]: value }));
  };

  // Validate form fields
  const validateForm = (): boolean => {
    const missing = formFields.filter(
      (f) => f.required && (!inputValues[f.name] || String(inputValues[f.name]).trim() === '')
    );
    if (missing.length > 0) {
      setErrorMessage(
        `Vui lòng nhập đầy đủ các trường bắt buộc: ${missing.map((f) => f.label).join(', ')}`
      );
      return false;
    }
    return true;
  };

  // 5. Button 1: [Lưu thay đổi / Lưu kịch bản]
  const handleSaveChange = async (): Promise<string | null> => {
    if (!selectedBlueprintId) {
      setErrorMessage('Vui lòng chọn Blueprint trước khi lưu.');
      return null;
    }
    if (!changeName.trim()) {
      setErrorMessage('Vui lòng nhập Tên Change để lưu.');
      return null;
    }

    setIsSavingChange(true);
    setErrorMessage(null);
    setSaveSuccessMessage(null);

    try {
      let targetChangeId = currentChangeId;

      if (targetChangeId) {
        // Cập nhật kịch bản đã có
        const updated = await changeApi.updateChange(targetChangeId, {
          name: changeName.trim(),
          description: changeDescription.trim() || undefined,
          inputs: inputValues,
        });
        setChangeMeta(updated);
      } else {
        // Tạo mới kịch bản
        const created = await changeApi.createChange({
          name: changeName.trim(),
          description: changeDescription.trim() || undefined,
          blueprint_id: selectedBlueprintId,
          inputs: inputValues,
        });
        targetChangeId = created.id;
        setCurrentChangeId(created.id);
        setChangeMeta(created);
        setSearchParams({ change_id: created.id });
      }

      // Xử lý Lịch Trình (Temporal Schedule)
      if (isScheduleEnabled && targetChangeId) {
        let computedCron: string | undefined = undefined;
        let computedInterval: number | undefined = undefined;
        let sType: ScheduleType = 'CRON';

        if (schedulePresetType === 'daily') {
          sType = 'CRON';
          const [hour, minute] = dailyTime.split(':');
          computedCron = `${parseInt(minute, 10)} ${parseInt(hour, 10)} * * *`;
        } else if (schedulePresetType === 'interval') {
          sType = 'INTERVAL';
          computedInterval = intervalSeconds;
        } else {
          sType = 'CRON';
          computedCron = cronExpression.trim();
        }

        if (existingSchedule) {
          // Cập nhật lịch trình hiện có
          const updatedSched = await scheduleApi.patchSchedule(existingSchedule.id, {
            name: `Lịch: ${changeName.trim()}`,
            inputs: inputValues,
            is_active: isScheduleActive,
            schedule_type: sType,
            cron_expression: computedCron,
            interval_seconds: computedInterval,
            overlap_policy: overlapPolicy,
          });
          setExistingSchedule(updatedSched);
        } else {
          // Tạo mới lịch trình liên kết với Change này
          const createdSched = await scheduleApi.createSchedule({
            name: `Lịch: ${changeName.trim()}`,
            description: `Tự động chạy định kỳ cho Change ${changeName.trim()}`,
            blueprint_id: selectedBlueprintId,
            change_id: targetChangeId,
            inputs: inputValues,
            schedule_type: sType,
            cron_expression: computedCron,
            interval_seconds: computedInterval,
            overlap_policy: overlapPolicy,
            is_active: isScheduleActive,
          });
          setExistingSchedule(createdSched);
        }
      } else if (!isScheduleEnabled && existingSchedule) {
        // Tắt schedule nếu người dùng bỏ chọn
        await scheduleApi.toggleSchedule(existingSchedule.id, false);
        setExistingSchedule((prev) => (prev ? { ...prev, is_active: false } : null));
      }

      setSaveSuccessMessage(
        currentChangeId
          ? `Đã cập nhật Change "${changeName}" thành công.`
          : `Đã lưu Change mới "${changeName}" thành công.`
      );
      setTimeout(() => setSaveSuccessMessage(null), 4000);
      return targetChangeId;
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi lưu Change hoặc lịch trình.');
      return null;
    } finally {
      setIsSavingChange(false);
    }
  };

  // 6. Button 2: [Chạy thử (Dry-run)]
  const handleDryRun = async () => {
    if (!validateForm()) return;

    setIsDispatching(true);
    setErrorMessage(null);
    setActiveExecution(null);
    setIsDryRunMode(true);

    try {
      const res = await executionApi.dispatch({
        change_ids: currentChangeId ? [currentChangeId] : undefined,
        blueprint_id: selectedBlueprintId,
        inputs: inputValues,
        run_name: `${runName.trim() || changeName.trim() || 'Scenario'} (Dry-run)`,
        dry_run: true,
      });

      const firstItem = res.items[0];
      if (firstItem && firstItem.workflow_id) {
        setActiveWorkflowId(firstItem.workflow_id);
        setTimeout(() => {
          monitorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 150);
      } else if (res.items.some((it) => it.status === 'FAILED')) {
        setErrorMessage(res.items.find((it) => it.status === 'FAILED')?.error_message || 'Kích hoạt thất bại');
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi kích hoạt phiên Chạy thử (Dry-run).');
    } finally {
      setIsDispatching(false);
    }
  };

  // 7. Button 3: [Kích hoạt ngay (Live Run)]
  const handleLiveRun = async () => {
    if (!validateForm()) return;

    setIsDispatching(true);
    setErrorMessage(null);
    setActiveExecution(null);
    setIsDryRunMode(false);

    try {
      const res = await executionApi.dispatch({
        change_ids: currentChangeId ? [currentChangeId] : undefined,
        blueprint_id: selectedBlueprintId,
        inputs: inputValues,
        run_name: runName.trim() || changeName.trim() || undefined,
        dry_run: false,
      });

      const firstItem = res.items[0];
      if (firstItem && firstItem.workflow_id) {
        setActiveWorkflowId(firstItem.workflow_id);
        setTimeout(() => {
          monitorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 150);
      } else if (res.items.some((it) => it.status === 'FAILED')) {
        setErrorMessage(res.items.find((it) => it.status === 'FAILED')?.error_message || 'Kích hoạt thất bại');
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi kích hoạt kịch bản.');
    } finally {
      setIsDispatching(false);
    }
  };

  const selectedBpMeta = blueprints.find((b) => b.blueprint_id === selectedBlueprintId);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', maxWidth: '1080px', margin: '0 auto', width: '100%', paddingBottom: '60px' }}>
      {/* Top Bar: Navigation & Page Context */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <button
          type="button"
          onClick={() => navigate('/changes')}
          style={{
            background: 'transparent',
            border: 'none',
            color: 'var(--text-secondary)',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            fontSize: '0.85rem',
            padding: '4px 0',
          }}
        >
          <ArrowLeft size={16} />
          <span>Danh sách Changes</span>
        </button>

        {isReadOnly && (
          <span
            style={{
              padding: '4px 10px',
              borderRadius: '6px',
              background: 'rgba(245, 158, 11, 0.12)',
              border: '1px solid rgba(245, 158, 11, 0.25)',
              color: '#fbbf24',
              fontSize: '0.78rem',
            }}
          >
            Chế độ chỉ xem
          </span>
        )}
      </div>

      {/* Main Container */}
      <div className="glass-panel" style={{ padding: '36px 40px', display: 'flex', flexDirection: 'column', gap: '32px' }}>
        {/* Header Block */}
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: '20px' }}>
          <div>
            <div style={{ fontSize: '0.78rem', textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--text-muted)', marginBottom: '4px' }}>
              {currentChangeId ? 'Chỉnh sửa Change' : 'Tạo mới Change'}
            </div>
            <h1 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              {currentChangeId ? (changeName || 'Kịch bản chưa đặt tên') : 'Cấu hình Change mới'}
            </h1>
          </div>

          {currentChangeId && (
            <div style={{ textAlign: 'right' }}>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>ID kịch bản: </span>
              <code style={{ fontSize: '0.75rem', color: 'var(--accent-cyan)' }}>{currentChangeId}</code>
            </div>
          )}
        </div>

        {isLoadingChange ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '60px 0', gap: '10px', color: 'var(--text-muted)' }}>
            <RefreshCw size={18} className="animate-spin" />
            <span>Đang nạp dữ liệu...</span>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
            {/* Section 1: Thông tin cơ bản */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                Thông tin chung
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '20px' }}>
                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label" style={{ fontSize: '0.82rem' }}>
                    Tên Change <span style={{ color: 'var(--accent-rose)' }}>*</span>
                  </label>
                  <input
                    type="text"
                    className="input-control"
                    value={changeName}
                    onChange={(e) => setChangeName(e.target.value)}
                    placeholder="VD: Tạo dự án Kanboard Q4"
                    disabled={isReadOnly}
                  />
                </div>

                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label" style={{ fontSize: '0.82rem' }}>
                    Blueprint áp dụng <span style={{ color: 'var(--accent-rose)' }}>*</span>
                  </label>
                  <select
                    className="input-control"
                    value={selectedBlueprintId}
                    onChange={(e) => setSelectedBlueprintId(e.target.value)}
                    disabled={isReadOnly || isLoadingBlueprints}
                    style={{ fontFamily: 'monospace', fontSize: '0.82rem' }}
                  >
                    {isLoadingBlueprints ? (
                      <option value="">Đang tải Blueprints...</option>
                    ) : (
                      blueprints.map((bp) => (
                        <option key={bp.blueprint_id} value={bp.blueprint_id}>
                          {bp.blueprint_id}
                        </option>
                      ))
                    )}
                  </select>
                </div>
              </div>

              {selectedBpMeta?.description && (
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', background: 'rgba(255,255,255,0.02)', padding: '8px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-subtle)' }}>
                  {selectedBpMeta.description}
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label" style={{ fontSize: '0.82rem' }}>
                    Tên phiên thực thi (Run name)
                  </label>
                  <input
                    type="text"
                    className="input-control"
                    value={runName}
                    onChange={(e) => setRunName(e.target.value)}
                    placeholder="VD: Run Kanboard - 08:30"
                    disabled={isReadOnly}
                  />
                </div>

                <div className="form-group" style={{ margin: 0 }}>
                  <label className="form-label" style={{ fontSize: '0.82rem' }}>
                    Ghi chú / Mô tả
                  </label>
                  <input
                    type="text"
                    className="input-control"
                    value={changeDescription}
                    onChange={(e) => setChangeDescription(e.target.value)}
                    placeholder="Mục đích hoặc phạm vi áp dụng..."
                    disabled={isReadOnly}
                  />
                </div>
              </div>
            </div>

            {/* Divider */}
            <div style={{ height: '1px', background: 'var(--border-subtle)' }} />

            {/* Section 2: Tham số quy trình (Inputs) */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                  <div style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                    Tham số quy trình
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Các giá trị đầu vào được truyền vào Blueprint khi chạy
                  </div>
                </div>

                {isInspecting && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    <RefreshCw size={12} className="animate-spin" />
                    <span>Đang nạp trường...</span>
                  </div>
                )}
              </div>

              {isInspecting ? (
                <div style={{ padding: '24px 0', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                  Đang cập nhật schema trường...
                </div>
              ) : formFields.length === 0 ? (
                <div style={{ padding: '16px', borderRadius: 'var(--radius-sm)', background: 'rgba(255,255,255,0.02)', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Blueprint này không yêu cầu tham số đầu vào.
                </div>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '18px' }}>
                  {formFields.map((field) => (
                    <div key={field.name} className="form-group" style={{ margin: 0 }}>
                      <label className="form-label" style={{ fontSize: '0.82rem' }}>
                        {field.label} {field.required && <span style={{ color: 'var(--accent-rose)' }}>*</span>}
                      </label>
                      <input
                        type={field.type === 'password' ? 'password' : field.type === 'number' ? 'number' : 'text'}
                        className="input-control"
                        value={inputValues[field.name] ?? ''}
                        onChange={(e) => handleInputChange(field.name, e.target.value)}
                        placeholder={field.placeholder || `Nhập ${field.label.toLowerCase()}...`}
                        disabled={isReadOnly}
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Divider */}
            <div style={{ height: '1px', background: 'var(--border-subtle)' }} />

            {/* Section 3: Lên lịch tự động (Schedule) */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                  <div style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                    Lên lịch chạy định kỳ
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Tự động kích hoạt kịch bản này trên Temporal Server theo lịch
                  </div>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: isReadOnly ? 'default' : 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={isScheduleEnabled}
                    onChange={(e) => !isReadOnly && setIsScheduleEnabled(e.target.checked)}
                    disabled={isReadOnly}
                    style={{ width: '16px', height: '16px', cursor: 'pointer' }}
                  />
                  <span style={{ fontSize: '0.85rem', fontWeight: 500, color: isScheduleEnabled ? 'var(--text-primary)' : 'var(--text-muted)' }}>
                    {isScheduleEnabled ? 'Đã bật' : 'Chưa bật'}
                  </span>
                </label>
              </div>

              {existingSchedule && (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 12px', borderRadius: 'var(--radius-sm)', background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border-subtle)', fontSize: '0.8rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Calendar size={14} color="var(--accent-indigo)" />
                    <span>Lịch trình hiện tại: <strong>{existingSchedule.name}</strong></span>
                    <span style={{ padding: '1px 6px', borderRadius: '4px', fontSize: '0.7rem', fontWeight: 600, background: existingSchedule.is_active ? 'rgba(16, 185, 129, 0.15)' : 'rgba(244, 63, 94, 0.15)', color: existingSchedule.is_active ? '#34d399' : '#fb7185' }}>
                      {existingSchedule.is_active ? 'Đang hoạt động' : 'Tạm dừng'}
                    </span>
                  </div>
                  <code style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{existingSchedule.temporal_schedule_id}</code>
                </div>
              )}

              {isScheduleEnabled && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', background: 'rgba(255,255,255,0.02)', padding: '16px 20px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-subtle)' }}>
                  {/* Preset Pills */}
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => setSchedulePresetType('daily')}
                      disabled={isReadOnly}
                      style={{
                        padding: '5px 12px',
                        fontSize: '0.8rem',
                        background: schedulePresetType === 'daily' ? 'rgba(99, 102, 241, 0.2)' : 'transparent',
                        borderColor: schedulePresetType === 'daily' ? 'var(--accent-indigo)' : 'var(--border-subtle)',
                        color: schedulePresetType === 'daily' ? '#ffffff' : 'var(--text-secondary)',
                      }}
                    >
                      Hằng ngày
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => setSchedulePresetType('interval')}
                      disabled={isReadOnly}
                      style={{
                        padding: '5px 12px',
                        fontSize: '0.8rem',
                        background: schedulePresetType === 'interval' ? 'rgba(99, 102, 241, 0.2)' : 'transparent',
                        borderColor: schedulePresetType === 'interval' ? 'var(--accent-indigo)' : 'var(--border-subtle)',
                        color: schedulePresetType === 'interval' ? '#ffffff' : 'var(--text-secondary)',
                      }}
                    >
                      Khoảng thời gian
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => setSchedulePresetType('custom_cron')}
                      disabled={isReadOnly}
                      style={{
                        padding: '5px 12px',
                        fontSize: '0.8rem',
                        background: schedulePresetType === 'custom_cron' ? 'rgba(99, 102, 241, 0.2)' : 'transparent',
                        borderColor: schedulePresetType === 'custom_cron' ? 'var(--accent-indigo)' : 'var(--border-subtle)',
                        color: schedulePresetType === 'custom_cron' ? '#ffffff' : 'var(--text-secondary)',
                      }}
                    >
                      Biểu thức Cron
                    </button>
                  </div>

                  {schedulePresetType === 'daily' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>Giờ chạy:</span>
                      <input
                        type="time"
                        className="input-control"
                        value={dailyTime}
                        onChange={(e) => setDailyTime(e.target.value)}
                        disabled={isReadOnly}
                        style={{ width: '130px', height: '34px' }}
                      />
                      <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Mỗi ngày lúc {dailyTime}</span>
                    </div>
                  )}

                  {schedulePresetType === 'interval' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>Lặp lại mỗi:</span>
                      <input
                        type="number"
                        min={1}
                        className="input-control"
                        value={intervalAmount}
                        onChange={(e) => {
                          const val = Math.max(1, parseInt(e.target.value, 10) || 1);
                          setIntervalAmount(val);
                          const mult = intervalUnit === 'hours' ? 3600 : intervalUnit === 'minutes' ? 60 : 1;
                          setIntervalSeconds(val * mult);
                        }}
                        disabled={isReadOnly}
                        style={{ width: '85px', height: '34px', textAlign: 'center' }}
                      />
                      <select
                        className="input-control"
                        value={intervalUnit}
                        onChange={(e) => {
                          const u = e.target.value as 'seconds' | 'minutes' | 'hours';
                          setIntervalUnit(u);
                          const mult = u === 'hours' ? 3600 : u === 'minutes' ? 60 : 1;
                          setIntervalSeconds(intervalAmount * mult);
                        }}
                        disabled={isReadOnly}
                        style={{ width: '100px', height: '34px' }}
                      >
                        <option value="minutes">Phút</option>
                        <option value="hours">Giờ</option>
                        <option value="seconds">Giây</option>
                      </select>
                      <div style={{ display: 'flex', gap: '4px', marginLeft: '6px' }}>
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
                              setIntervalSeconds(quick.amount * mult);
                            }}
                            style={{
                              padding: '2px 8px',
                              fontSize: '0.72rem',
                              borderRadius: '4px',
                              background: 'rgba(255, 255, 255, 0.05)',
                              border: '1px solid rgba(255, 255, 255, 0.1)',
                              color: 'var(--text-secondary)',
                              cursor: 'pointer',
                            }}
                          >
                            {quick.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {schedulePresetType === 'custom_cron' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>Cron:</span>
                      <input
                        type="text"
                        className="input-control"
                        value={cronExpression}
                        onChange={(e) => setCronExpression(e.target.value)}
                        placeholder="0 8 * * *"
                        disabled={isReadOnly}
                        style={{ width: '200px', height: '34px', fontFamily: 'monospace' }}
                      />
                    </div>
                  )}

                  <div style={{ display: 'flex', alignItems: 'center', gap: '24px', paddingTop: '4px' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={isScheduleActive}
                        onChange={(e) => setIsScheduleActive(e.target.checked)}
                        disabled={isReadOnly}
                      />
                      <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Kích hoạt ngay khi lưu</span>
                    </label>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }} title="Chính sách khi đến giờ hẹn mà lần chạy trước vẫn chưa kết thúc (Overlap Policy)">
                        Khi lượt trước chưa xong:
                      </span>
                      <select
                        className="input-control"
                        value={overlapPolicy}
                        onChange={(e) => setOverlapPolicy(e.target.value as OverlapPolicy)}
                        disabled={isReadOnly}
                        style={{ height: '32px', fontSize: '0.78rem' }}
                      >
                        <option value="BUFFER_ONE">Chờ xong rồi chạy (Xếp hàng 1 lượt)</option>
                        <option value="SKIP">Bỏ qua lần này (Đợi chu kỳ sau)</option>
                        <option value="CANCEL_OTHER">Hủy lượt cũ (Chạy lượt mới ngay)</option>
                      </select>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Notifications */}
            {saveSuccessMessage && (
              <div style={{ padding: '12px 16px', borderRadius: 'var(--radius-sm)', background: 'rgba(16, 185, 129, 0.1)', border: '1px solid rgba(16, 185, 129, 0.25)', color: '#34d399', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <CheckCircle size={16} />
                <span>{saveSuccessMessage}</span>
              </div>
            )}

            {errorMessage && (
              <div style={{ padding: '12px 16px', borderRadius: 'var(--radius-sm)', background: 'rgba(244, 63, 94, 0.1)', border: '1px solid rgba(244, 63, 94, 0.25)', color: '#fb7185', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <AlertCircle size={16} />
                <span>{errorMessage}</span>
              </div>
            )}

            {/* Action Buttons Toolbar */}
            {!isReadOnly && (
              <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: '12px', paddingTop: '16px', borderTop: '1px solid var(--border-subtle)' }}>
                {/* Save */}
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleSaveChange}
                  disabled={isSavingChange || isDispatching}
                  style={{ padding: '9px 18px' }}
                >
                  <Save size={15} />
                  <span>{isSavingChange ? 'Đang lưu...' : currentChangeId ? 'Lưu thay đổi' : 'Lưu kịch bản'}</span>
                </button>

                {/* Dry-run */}
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleDryRun}
                  disabled={isDispatching || isSavingChange}
                  style={{
                    padding: '9px 18px',
                    color: 'var(--accent-cyan)',
                    borderColor: 'rgba(6, 182, 212, 0.35)',
                    background: 'rgba(6, 182, 212, 0.05)',
                  }}
                  title="Chạy thử nghiệm toàn bộ luồng trên môi trường mục tiêu nhưng bỏ qua các bước chốt ghi (Commit Points)"
                >
                  <Play size={15} />
                  <span>{isDispatching && isDryRunMode ? 'Đang kích hoạt...' : 'Chạy thử (Dry-run)'}</span>
                </button>

                {/* Live Run */}
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleLiveRun}
                  disabled={isDispatching || isSavingChange}
                  style={{ padding: '9px 22px' }}
                >
                  <Send size={15} />
                  <span>{isDispatching && !isDryRunMode ? 'Đang kích hoạt...' : 'Kích hoạt ngay'}</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* In-Place Execution Monitor */}
      {activeWorkflowId && (
        <div
          ref={monitorRef}
          className="glass-panel"
          style={{
            padding: '24px 30px',
            display: 'flex',
            flexDirection: 'column',
            gap: '16px',
            border: isDryRunMode ? '1px solid rgba(6, 182, 212, 0.3)' : '1px solid rgba(99, 102, 241, 0.3)',
          }}
        >
          {/* Monitor Header */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <div style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                Tiến độ thực thi trực tiếp
              </div>
              <span
                style={{
                  fontSize: '0.72rem',
                  fontWeight: 600,
                  padding: '2px 8px',
                  borderRadius: '4px',
                  background: isDryRunMode ? 'rgba(6, 182, 212, 0.15)' : 'rgba(99, 102, 241, 0.15)',
                  color: isDryRunMode ? 'var(--accent-cyan)' : '#a5b4fc',
                }}
              >
                {isDryRunMode ? 'Chế độ Dry-run' : 'Chạy thực tế'}
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              {activeExecution ? (
                <span
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 700,
                    padding: '2px 10px',
                    borderRadius: '12px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    background:
                      activeExecution.status === 'SUCCESS' || activeExecution.status === 'COMPLETED'
                        ? 'rgba(16, 185, 129, 0.15)'
                        : activeExecution.status === 'FAILED'
                          ? 'rgba(244, 63, 94, 0.15)'
                          : 'rgba(6, 182, 212, 0.15)',
                    color:
                      activeExecution.status === 'SUCCESS' || activeExecution.status === 'COMPLETED'
                        ? '#34d399'
                        : activeExecution.status === 'FAILED'
                          ? '#fb7185'
                          : '#38bdf8',
                  }}
                >
                  {isPollingExecution && <RefreshCw size={11} className="animate-spin" />}
                  <span>{activeExecution.status}</span>
                </span>
              ) : (
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Đang khởi tạo...</span>
              )}

              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: '4px 10px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '4px' }}
                onClick={() => navigate(`/executions/by-wf/${activeWorkflowId}`)}
              >
                <span>Chi tiết đầy đủ</span>
                <ExternalLink size={12} />
              </button>

              <button
                type="button"
                onClick={() => setActiveWorkflowId(null)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                title="Đóng panel"
              >
                <XCircle size={16} />
              </button>
            </div>
          </div>

          {/* Workflow Metadata */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span>Workflow ID:</span>
              <code style={{ color: 'var(--accent-cyan)' }}>{activeWorkflowId}</code>
              <button
                type="button"
                onClick={handleCopyWfId}
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: copiedWfId ? '#34d399' : 'var(--text-muted)' }}
              >
                {copiedWfId ? <Check size={12} /> : <Copy size={12} />}
              </button>
            </div>

            <div style={{ display: 'flex', gap: '16px' }}>
              {activeExecution?.total_duration_ms !== undefined && (
                <span>Thời gian: {(activeExecution.total_duration_ms / 1000).toFixed(2)}s</span>
              )}
              {activeExecution?.started_at && (
                <span>Bắt đầu: {new Date(activeExecution.started_at).toLocaleTimeString('vi-VN')}</span>
              )}
            </div>
          </div>

          {/* Error Message */}
          {activeExecution?.error_message && (
            <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: 'rgba(244, 63, 94, 0.1)', border: '1px solid rgba(244, 63, 94, 0.25)', color: '#fb7185', fontSize: '0.82rem' }}>
              {activeExecution.error_message}
            </div>
          )}

          {/* Actions Timeline */}
          <div>
            {!activeExecution || activeExecution.action_results.length === 0 ? (
              <div style={{ padding: '20px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                <RefreshCw size={14} className="animate-spin" style={{ display: 'inline', marginRight: '6px' }} />
                Đang truyền tác vụ tới Worker...
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                {activeExecution.action_results.map((action: ActionResult) => {
                  const isExpanded = expandedActionIds[action.id];
                  const isSuccess = action.status === 'SUCCESS' || action.status === 'COMPLETED';
                  const isFailed = action.status === 'FAILED';

                  return (
                    <div key={action.id} style={{ borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-subtle)', background: 'rgba(0,0,0,0.15)' }}>
                      <div
                        onClick={() => toggleActionExpand(action.id)}
                        style={{ padding: '8px 12px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', cursor: 'pointer', fontSize: '0.82rem' }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                          <span style={{ color: 'var(--text-muted)' }}>#{action.execution_order}</span>
                          <span style={{ fontWeight: 600 }}>{action.action_name || action.action_id}</span>
                          {action.has_crossed_commit_point && (
                            <span style={{ fontSize: '0.68rem', padding: '1px 5px', borderRadius: '3px', background: 'rgba(245, 158, 11, 0.15)', color: '#fbbf24' }}>
                              Commit Point
                            </span>
                          )}
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                          <span style={{ color: 'var(--text-muted)' }}>{(action.duration_ms / 1000).toFixed(2)}s</span>
                          <span style={{ fontWeight: 600, color: isSuccess ? '#34d399' : isFailed ? '#fb7185' : '#38bdf8' }}>
                            {action.status}
                          </span>
                        </div>
                      </div>

                      {isExpanded && (
                        <div style={{ padding: '8px 12px 8px 32px', borderTop: '1px solid var(--border-subtle)', background: 'rgba(0,0,0,0.1)', fontSize: '0.78rem', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                          {action.step_results.length === 0 ? (
                            <div style={{ color: 'var(--text-muted)' }}>Không có thông tin step.</div>
                          ) : (
                            action.step_results.map((st) => (
                              <div key={st.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '2px 0' }}>
                                <span style={{ color: 'var(--text-secondary)' }}>Step {st.step_order}: {st.step_id}</span>
                                <span style={{ color: st.status === 'SUCCESS' ? '#34d399' : st.status === 'FAILED' ? '#fb7185' : 'var(--text-muted)' }}>
                                  {st.status} ({(st.duration_ms / 1000).toFixed(2)}s)
                                </span>
                              </div>
                            ))
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
