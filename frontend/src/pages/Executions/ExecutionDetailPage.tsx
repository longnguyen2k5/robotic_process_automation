import React, { useState, useEffect, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Activity,
  Clock,
  Layers,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Download,
  Image as ImageIcon,
  RefreshCw,
  Sparkles,
  Terminal,
  ExternalLink,
  SkipForward,
  Play,
  Columns,
  List,
  Maximize2,
  Minimize2,
  Database,
} from 'lucide-react';
import { compilerApi } from '../../services/compiler_api';
import { ExecutionFlowVisualizer } from '../../components/ExecutionFlowVisualizer';
import { ActionInspector } from '../../components/executions/ActionInspector';
import { ExecutionDataViewer } from '../../components/executions/ExecutionDataViewer';
import { executionApi } from '../../services/execution_api';
import { PlanRunDetail, WorkflowSnapshot, ActionResult } from '../../types/execution';
import { StatusBadge } from '../../components/common/Badge';

export const ExecutionDetailPage: React.FC = () => {
  const { id, workflowId } = useParams<{ id?: string; workflowId?: string }>();
  const navigate = useNavigate();

  const [detail, setDetail] = useState<PlanRunDetail | null>(null);
  const [snapshots, setSnapshots] = useState<WorkflowSnapshot[]>([]);
  const [expandedActions, setExpandedActions] = useState<Record<string, boolean>>({});
  const [selectedScreenshotUrl, setSelectedScreenshotUrl] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<'split' | 'list'>('split');
  const [contextViewMode, setContextViewMode] = useState<'split' | 'tabs'>('split');
  const [activeContextTab, setActiveContextTab] = useState<'outputs' | 'inputs' | 'context'>('outputs');
  const [selectedActionId, setSelectedActionId] = useState<string | null>(null);
  const [parsedBlueprint, setParsedBlueprint] = useState<any | null>(null);

  // Tổng hợp outputs từ final_context hoặc từ từng action_results
  const aggregatedOutputs = useMemo(() => {
    if (!detail) return {};
    if (detail.final_context && typeof detail.final_context === 'object') {
      if (detail.final_context.outputs && Object.keys(detail.final_context.outputs).length > 0) {
        return detail.final_context.outputs;
      }
    }
    const fromActions: Record<string, any> = {};
    if (detail.action_results && Array.isArray(detail.action_results)) {
      detail.action_results.forEach((a) => {
        if (a.outputs && Object.keys(a.outputs).length > 0) {
          fromActions[a.action_id || a.action_name] = a.outputs;
        }
      });
    }
    if (Object.keys(fromActions).length > 0) {
      return fromActions;
    }
    return detail.final_context || {};
  }, [detail]);


  useEffect(() => {
    if (detail?.blueprint_id && !parsedBlueprint) {
      let blueprintId = detail.blueprint_id;
      if (blueprintId.endsWith('.yaml')) {
        blueprintId = blueprintId.replace('.yaml', '');
      }
      compilerApi.getParsedBlueprint(blueprintId)
        .then(res => setParsedBlueprint(res))
        .catch(err => console.error('Lỗi tải parsed blueprint:', err));
    }
  }, [detail?.blueprint_id, parsedBlueprint]);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchDetail = async () => {
    try {
      const targetId = workflowId || id;
      if (!targetId) return;

      const data = await executionApi.getExecutionDetail(targetId);
      setDetail(data);


      // Auto expand all actions
      const expanded: Record<string, boolean> = {};
      data.action_results.forEach((a) => {
        expanded[a.id] = true;
      });
      setExpandedActions(expanded);

      // Fetch realtime snapshots if available
      if (data.workflow_id) {
        const snapList = await executionApi.getWorkflowSnapshots(data.workflow_id);
        setSnapshots(snapList);
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Không tìm thấy dữ liệu lượt chạy.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDetail();
  }, [id, workflowId]);

  // Live polling for running workflows: Tự động đồng bộ từ Temporal sang DB định kỳ mỗi 3s
  useEffect(() => {
    if (detail?.status === 'RUNNING' && detail?.workflow_id) {
      let isCancelled = false;
      let consecutiveErrors = 0;

      const syncAndRefresh = async () => {
        try {
          await executionApi.syncExecution(detail.workflow_id, 'AUTO');
          consecutiveErrors = 0;
        } catch {
          consecutiveErrors += 1;
        }
        if (!isCancelled) {
          await fetchDetail();
        }
      };

      const timer = setInterval(() => {
        // Nếu lỗi liên tiếp quá 6 lần (khoảng 18 giây), tạm dừng polling để tránh spam máy chủ
        if (consecutiveErrors >= 6) {
          clearInterval(timer);
          return;
        }
        syncAndRefresh();
      }, 3000);

      return () => {
        isCancelled = true;
        clearInterval(timer);
      };
    }
  }, [detail?.status, detail?.workflow_id]);

  const toggleAction = (actionId: string) => {
    setExpandedActions((prev) => ({ ...prev, [actionId]: !prev[actionId] }));
  };



  // Tự động chọn Action ưu tiên: Action đầu tiên bị FAILED, nếu không có thì Action đầu tiên
  useEffect(() => {
    if (detail?.action_results && detail.action_results.length > 0 && !selectedActionId) {
      const failed = detail.action_results.find((a) => a.status === 'FAILED');
      const targetId = failed ? (failed.action_id || failed.id) : (detail.action_results[0].action_id || detail.action_results[0].id);
      setSelectedActionId(targetId);
    }
  }, [detail?.action_results, selectedActionId]);

  // Xác định action đang được chọn cho ActionInspector
  const selectedAction: ActionResult | null = (detail?.action_results || []).find(
    (a) => a.id === selectedActionId || a.action_id === selectedActionId || a.action_name === selectedActionId
  ) || (detail?.action_results && detail.action_results.length > 0 ? detail.action_results[0] : null);

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '400px', color: 'var(--text-secondary)' }}>
        <span className="dot-pulse" style={{ color: 'var(--accent-cyan)' }}></span>
        <span style={{ marginLeft: '12px' }}>Đang tải cây thực thi...</span>
      </div>
    );
  }

  if (!detail) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <button className="btn btn-secondary" style={{ width: 'fit-content' }} onClick={() => navigate('/dashboard')}>
          <ArrowLeft size={16} /> Quay lại Dashboard
        </button>
        <div className="glass-panel" style={{ padding: '40px', textAlign: 'center', color: '#fb7185' }}>
          {errorMessage || 'Không tìm thấy thông tin lượt chạy.'}
        </div>
      </div>
    );
  }

  const latestSnapshot = snapshots.length > 0 ? snapshots[snapshots.length - 1] : null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Top navigation */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
        <button className="btn btn-secondary" onClick={() => navigate('/dashboard')}>
          <ArrowLeft size={16} /> Về Dashboard
        </button>

        <div>
          {detail.status === 'RUNNING' && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '6px 14px',
              background: 'rgba(56, 189, 248, 0.1)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              borderRadius: '8px',
              fontSize: '0.82rem',
              color: '#38bdf8',
            }}>
              <span className="dot-pulse" style={{ color: '#38bdf8', width: '8px', height: '8px' }}></span>
              <span>Đang thực thi (Polling 3s)...</span>
            </div>
          )}
        </div>
      </div>

      {/* Main Info Card */}
      <div className="glass-panel" style={{ padding: '24px' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <StatusBadge status={detail.status} />
              <h1 style={{ fontSize: '1.4rem' }}>{detail.run_name || detail.workflow_id}</h1>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginTop: '10px', fontSize: '0.85rem', color: 'var(--text-secondary)', flexWrap: 'wrap' }}>
              <div>Workflow ID: <strong style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>{detail.workflow_id}</strong></div>
              <div>Blueprint: <strong style={{ color: 'var(--accent-cyan)' }}>{detail.blueprint_id}</strong></div>
              <div>Thời gian chạy: <strong>{(detail.total_duration_ms / 1000).toFixed(2)}s</strong></div>
              <div>Bắt đầu: <strong>{new Date(detail.started_at).toLocaleString('vi-VN')}</strong></div>
            </div>
          </div>
        </div>

        {/* Live Progress Bar if Running */}
        {detail.status === 'RUNNING' && latestSnapshot && (
          <div style={{ marginTop: '20px', padding: '16px', borderRadius: 'var(--radius-md)', background: 'rgba(6, 182, 212, 0.08)', border: '1px solid rgba(6, 182, 212, 0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: '8px' }}>
              <span style={{ fontWeight: 600, color: 'var(--accent-cyan)' }}>
                Đang thực thi: {latestSnapshot.current_node_name || 'Workflow Processing'}
              </span>
              <span>{latestSnapshot.progress_percent || 0}%</span>
            </div>
            <div style={{ width: '100%', height: '8px', background: 'rgba(255,255,255,0.1)', borderRadius: '4px', overflow: 'hidden' }}>
              <div style={{ width: `${latestSnapshot.progress_percent || 0}%`, height: '100%', background: 'var(--gradient-primary)', transition: 'width 0.3s ease' }} />
            </div>
          </div>
        )}

        {/* Error banner if Failed */}
        {detail.status === 'FAILED' && detail.error_message && (
          <div style={{
            marginTop: '20px',
            padding: '14px 18px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.3)',
            color: '#fb7185',
            fontSize: '0.875rem'
          }}>
            <strong>Lỗi thực thi:</strong> {detail.error_message} (tại Action: {detail.failed_action_id || 'N/A'})
          </div>
        )}

        {/* Execution Payload & Data Inspector Section */}
        <div style={{ marginTop: '24px', paddingTop: '20px', borderTop: '1px solid var(--border-subtle)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '14px', flexWrap: 'wrap', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Database size={17} color="var(--accent-cyan)" />
              <h3 style={{ fontSize: '0.95rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                Dữ Liệu Thực Thi & Kết Quả (Execution Data & Payload)
              </h3>
            </div>

            {/* Switch view mode: Split (2 Cột) vs Tabs (Toàn chiều rộng) */}
            <div style={{ display: 'flex', background: 'rgba(0, 0, 0, 0.35)', borderRadius: '7px', padding: '3px', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
              <button
                type="button"
                onClick={() => setContextViewMode('split')}
                style={{
                  background: contextViewMode === 'split' ? 'rgba(255, 255, 255, 0.12)' : 'transparent',
                  border: 'none',
                  color: contextViewMode === 'split' ? '#fff' : 'var(--text-muted)',
                  borderRadius: '5px',
                  padding: '4px 10px',
                  fontSize: '0.74rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px'
                }}
              >
                <Columns size={13} />
                <span>Song song (2 Cột)</span>
              </button>

              <button
                type="button"
                onClick={() => setContextViewMode('tabs')}
                style={{
                  background: contextViewMode === 'tabs' ? 'rgba(255, 255, 255, 0.12)' : 'transparent',
                  border: 'none',
                  color: contextViewMode === 'tabs' ? '#fff' : 'var(--text-muted)',
                  borderRadius: '5px',
                  padding: '4px 10px',
                  fontSize: '0.74rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px'
                }}
              >
                <List size={13} />
                <span>Theo Thẻ (Tabs)</span>
              </button>
            </div>
          </div>

          {contextViewMode === 'split' ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: '16px' }}>
              <div>
                <ExecutionDataViewer
                  data={detail.inputs || {}}
                  title="Biến Đầu Vào (Inputs)"
                  badge="Params"
                  variant="sky"
                  maxHeight="340px"
                />
              </div>

              <div>
                <ExecutionDataViewer
                  data={aggregatedOutputs}
                  title="Kết Quả Đầu Ra (Outputs)"
                  badge="Result"
                  variant="emerald"
                  maxHeight="340px"
                />
              </div>
            </div>
          ) : (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
                <button
                  type="button"
                  onClick={() => setActiveContextTab('outputs')}
                  className={`btn ${activeContextTab === 'outputs' ? 'btn-primary' : 'btn-secondary'}`}
                  style={{ fontSize: '0.78rem', padding: '5px 14px' }}
                >
                  Kết Quả Đầu Ra (Outputs)
                </button>
                <button
                  type="button"
                  onClick={() => setActiveContextTab('inputs')}
                  className={`btn ${activeContextTab === 'inputs' ? 'btn-primary' : 'btn-secondary'}`}
                  style={{ fontSize: '0.78rem', padding: '5px 14px' }}
                >
                  Biến Đầu Vào (Inputs)
                </button>
                <button
                  type="button"
                  onClick={() => setActiveContextTab('context')}
                  className={`btn ${activeContextTab === 'context' ? 'btn-primary' : 'btn-secondary'}`}
                  style={{ fontSize: '0.78rem', padding: '5px 14px' }}
                >
                  Toàn Bộ Bối Cảnh (Final Context)
                </button>
              </div>

              {activeContextTab === 'outputs' && (
                <ExecutionDataViewer
                  data={aggregatedOutputs}
                  title="Kết Quả Đầu Ra (Outputs)"
                  badge="Execution Results"
                  variant="emerald"
                  maxHeight="420px"
                />
              )}

              {activeContextTab === 'inputs' && (
                <ExecutionDataViewer
                  data={detail.inputs || {}}
                  title="Biến Đầu Vào (Inputs)"
                  badge="Input Parameters"
                  variant="sky"
                  maxHeight="420px"
                />
              )}

              {activeContextTab === 'context' && (
                <ExecutionDataViewer
                  data={detail.final_context || {}}
                  title="Toàn Bộ Bối Cảnh Thực Thi (Final Context)"
                  badge="All State"
                  variant="indigo"
                  maxHeight="420px"
                />
              )}
            </div>
          )}
        </div>
      </div>

      {/* Execution Results View */}
      <div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px', flexWrap: 'wrap', gap: '12px' }}>
          <h2 style={{ fontSize: '1.25rem', display: 'flex', alignItems: 'center', gap: '8px', margin: 0 }}>
            <Layers size={20} color="var(--accent-indigo)" />
            <span>
              {viewMode === 'split' ? 'Sơ Đồ Thực Thi & Video Audit (Split-Screen)' : 'Danh Sách Chi Tiết Các Action'}
            </span>
          </h2>
          <div style={{ display: 'flex', background: '#0b1120', borderRadius: '8px', padding: '4px', border: '1px solid #1e293b' }}>
            <button 
              className={`btn ${viewMode === 'split' ? 'btn-primary' : ''}`}
              style={{
                padding: '6px 14px',
                fontSize: '0.85rem',
                background: viewMode === 'split' ? 'var(--accent-indigo)' : 'transparent',
                border: 'none',
                color: viewMode === 'split' ? '#fff' : 'var(--text-muted)',
                display: 'flex',
                alignItems: 'center',
                gap: '6px'
              }}
              onClick={() => setViewMode('split')}
            >
              <Columns size={15} />
              <span>Sơ Đồ & Video (Split 50/50)</span>
            </button>
            <button 
              className={`btn ${viewMode === 'list' ? 'btn-primary' : ''}`}
              style={{
                padding: '6px 14px',
                fontSize: '0.85rem',
                background: viewMode === 'list' ? 'var(--accent-indigo)' : 'transparent',
                border: 'none',
                color: viewMode === 'list' ? '#fff' : 'var(--text-muted)',
                display: 'flex',
                alignItems: 'center',
                gap: '6px'
              }}
              onClick={() => setViewMode('list')}
            >
              <List size={15} />
              <span>Danh Sách Thô</span>
            </button>
          </div>
        </div>

        {detail.action_results.length === 0 ? (
          <div className="glass-panel" style={{ padding: '32px', textAlign: 'center', color: 'var(--text-muted)' }}>
            Chưa có kết quả Action nào được ghi nhận.
          </div>
        ) : viewMode === 'split' ? (
          /* Split View 50/50 Layout */
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)',
              gap: '20px',
              alignItems: 'stretch',
            }}
          >
            {/* Cột trái: Sơ đồ Flow trực quan */}
            <div
              className="glass-panel"
              style={{
                height: '750px',
                display: 'flex',
                flexDirection: 'column',
                overflow: 'hidden',
                borderRadius: 'var(--radius-lg)',
                border: '1px solid var(--border-subtle)',
              }}
            >
              <div
                style={{
                  padding: '12px 18px',
                  background: 'rgba(255, 255, 255, 0.02)',
                  borderBottom: '1px solid var(--border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.88rem', fontWeight: 600 }}>
                  <Sparkles size={16} color="var(--accent-cyan)" />
                  <span>Sơ Đồ Tiến Trình Thực Thi</span>
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Nhấp vào Action để xem Video & Chi tiết bên phải
                </span>
              </div>

              <div style={{ flex: 1, position: 'relative' }}>
                {parsedBlueprint ? (
                  <ExecutionFlowVisualizer
                    parsedBlueprint={parsedBlueprint}
                    actionResults={detail.action_results}
                    selectedActionId={selectedActionId || undefined}
                    onSelectAction={(actionId) => setSelectedActionId(actionId)}
                  />
                ) : (
                  <div
                    style={{
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: 'var(--text-muted)',
                      gap: '12px',
                    }}
                  >
                    <RefreshCw size={24} className="spin" style={{ color: 'var(--accent-indigo)' }} />
                    <span style={{ fontSize: '0.88rem' }}>Đang nạp sơ đồ Blueprint...</span>
                  </div>
                )}
              </div>
            </div>

            {/* Cột phải: Action Inspector (Video Audit + Screenshots + Steps) */}
            <div style={{ height: '750px', overflowY: 'auto' }}>
              <ActionInspector
                action={selectedAction}
                allActions={detail.action_results}
                onSelectAction={(actionId) => setSelectedActionId(actionId)}
              />
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
            {detail.action_results.map((action, actionIndex) => {
              const isExpanded = !!expandedActions[action.id];
              const isSuccess = action.status === 'SUCCESS';

              return (
                <div key={action.id} className="glass-panel" style={{ overflow: 'hidden' }}>
                  {/* Action Header */}
                  <div
                    onClick={() => toggleAction(action.id)}
                    style={{
                      padding: '16px 20px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      cursor: 'pointer',
                      background: 'rgba(255,255,255,0.02)',
                      borderBottom: isExpanded ? '1px solid var(--border-subtle)' : 'none',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      {isExpanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                      <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                        #{action.execution_order || actionIndex + 1}
                      </span>
                      <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>{action.action_name}</span>
                      <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>({action.action_id})</span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                        <Clock size={14} />
                        <span>{(action.duration_ms / 1000).toFixed(2)}s</span>
                      </div>
                      <StatusBadge status={action.status} />
                    </div>
                  </div>

                  {/* Action Expanded Body */}
                  {isExpanded && (
                    <div style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
                      {/* Action Artifacts (Video, Screenshots) */}
                      {(action.video_url || action.screenshot_url || action.trace_url) && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', paddingBottom: '12px', borderBottom: '1px solid var(--border-subtle)', flexWrap: 'wrap' }}>
                          {action.video_url && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ fontSize: '0.8rem', padding: '6px 12px', borderColor: 'rgba(99, 102, 241, 0.4)' }}
                              onClick={() => {
                                setSelectedActionId(action.id);
                                setViewMode('split');
                              }}
                            >
                              <Play size={14} color="var(--accent-indigo)" />
                              <span>Xem Video Audit</span>
                            </button>
                          )}

                          {action.screenshot_url && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ fontSize: '0.8rem', padding: '6px 12px' }}
                              onClick={() => {
                                const cleanPath = action.screenshot_url?.replace('/api/v1/media/screenshots/', '') || '';
                                setSelectedScreenshotUrl(`/api/v1/media/screenshots/${cleanPath}`);
                              }}
                            >
                              <ImageIcon size={14} color="var(--accent-cyan)" />
                              <span>Xem Ảnh Chụp (Screenshot)</span>
                            </button>
                          )}

                          {action.trace_url && (
                            <a
                              href={`/api/v1/media/traces/${action.trace_url.replace('/api/v1/media/traces/', '')}`}
                              target="_blank"
                              rel="noreferrer"
                              className="btn btn-secondary"
                              style={{ fontSize: '0.8rem', padding: '6px 12px', textDecoration: 'none' }}
                            >
                              <Download size={14} color="var(--text-muted)" />
                              <span>Tải Trace Zip</span>
                            </a>
                          )}
                        </div>
                      )}

                      {/* Action Outputs */}
                      {action.outputs && Object.keys(action.outputs).length > 0 && (
                        <div style={{ marginTop: '4px' }}>
                          <ExecutionDataViewer
                            data={action.outputs}
                            title={`Dữ Liệu Trả Về (Action Outputs): ${action.action_name}`}
                            badge={action.action_id}
                            maxHeight="280px"
                            variant="emerald"
                          />
                        </div>
                      )}

                      {/* Step Results List */}
                      <div>
                        <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '10px' }}>
                          Các Bước Thực Thi (Step Execution)
                        </div>

                        {action.step_results.length === 0 ? (
                          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Không có chi tiết step.</div>
                        ) : (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            {action.step_results.map((step) => (
                              <div
                                key={step.id}
                                style={{
                                  padding: '12px 14px',
                                  borderRadius: 'var(--radius-md)',
                                  background: 'rgba(0,0,0,0.2)',
                                  border: '1px solid var(--border-subtle)',
                                  display: 'flex',
                                  flexDirection: 'column',
                                  gap: '6px'
                                }}
                              >
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.875rem' }}>
                                    {step.status === 'SUCCESS' ? (
                                      <CheckCircle2 size={16} color="#34d399" />
                                    ) : step.status === 'SKIPPED' ? (
                                      <SkipForward size={16} color="#fbbf24" />
                                    ) : (
                                      <XCircle size={16} color="#fb7185" />
                                    )}
                                    <span style={{ fontWeight: 600 }}>Bước #{step.step_order}: {step.step_id}</span>
                                  </div>
                                  <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{step.duration_ms.toFixed(0)}ms</span>
                                </div>

                                {step.error_message && (
                                  <div style={{ fontSize: '0.8rem', color: '#fb7185', marginTop: '4px' }}>
                                    Lỗi: {step.error_message} ({step.error_code})
                                  </div>
                                )}

                                {step.assigned_data && (
                                    <div style={{ marginTop: '4px' }}>
                                      <pre style={{
                                        fontSize: '0.75rem',
                                        padding: '8px 12px',
                                        borderRadius: '6px',
                                        background: '#070a12',
                                        color: '#38bdf8',
                                        fontFamily: 'var(--font-mono)',
                                        overflowX: 'auto'
                                      }}>
                                        {JSON.stringify(step.assigned_data, null, 2)}
                                      </pre>
                                    </div>
                                  )}

                                  {/* Step Iterations */}
                                  {step.iterations && step.iterations.length > 0 && (
                                    <div style={{ marginTop: '8px', borderTop: '1px dashed rgba(255,255,255,0.1)', paddingTop: '8px' }}>
                                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '8px' }}>Vòng Lặp (Iterations)</div>
                                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                                        {step.iterations.map(iter => (
                                          <div key={iter.id} style={{ display: 'flex', flexDirection: 'column', padding: '10px', background: 'rgba(255,255,255,0.03)', borderRadius: '6px', border: '1px solid rgba(255,255,255,0.05)', fontSize: '0.75rem' }}>
                                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                                              <span style={{ color: 'var(--accent-cyan)', fontWeight: 600 }}>Lần #{iter.loop_index + 1}: {iter.loop_item_repr}</span>
                                              <span style={{ color: iter.status === 'SUCCESS' ? '#34d399' : '#fb7185' }}>{iter.status} ({iter.duration_ms}ms)</span>
                                            </div>
                                            {iter.error_message && <div style={{ color: '#fb7185', marginTop: '6px' }}>Lỗi: {iter.error_message}</div>}
                                            {iter.extracted_data && (
                                              <pre style={{ marginTop: '6px', padding: '6px 10px', background: '#0b1120', borderRadius: '4px', color: '#c4b5fd', overflowX: 'auto' }}>
                                                {JSON.stringify(iter.extracted_data, null, 2)}
                                              </pre>
                                            )}
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Screenshot Modal Viewer */}
      {selectedScreenshotUrl && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0,0,0,0.85)',
            backdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
            padding: '40px'
          }}
          onClick={() => setSelectedScreenshotUrl(null)}
        >
          <div style={{ maxWidth: '90vw', maxHeight: '90vh', position: 'relative' }} onClick={(e) => e.stopPropagation()}>
            <img
              src={selectedScreenshotUrl}
              alt="Screenshot Audit"
              style={{ maxWidth: '100%', maxHeight: '85vh', borderRadius: '12px', border: '1px solid rgba(255,255,255,0.2)' }}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '12px' }}>
              <button className="btn btn-secondary" onClick={() => setSelectedScreenshotUrl(null)}>
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
