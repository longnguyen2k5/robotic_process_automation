import React, { useEffect, useState } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  Node,
  Edge,
  Handle,
  Position,
  useNodesState,
  useEdgesState,
  useReactFlow,
  ReactFlowProvider,
  MarkerType
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import dagre from 'dagre';
import { ActionResult, StepResult } from '../types/execution';
import { Copy, Check, X, AlertTriangle } from 'lucide-react';

interface ExecutionFlowVisualizerProps {
  parsedBlueprint: any;
  actionResults: ActionResult[];
  selectedActionId?: string | null;
  onSelectAction?: (actionId: string, actionResult?: ActionResult) => void;
}

interface ErrorModalData {
  title: string;
  errorCode?: string;
  errorMessage: string;
}

// Layout Constants
const STEP_WIDTH = 320;
const STEP_NORMAL_HEIGHT = 52;
const STEP_ERROR_HEIGHT = 110;
const RANK_SEP = 45;
const NODE_SEP = 120;

// --- Custom Nodes ---

const ActionGroupNode = ({ data }: any) => {
  const isSelected = Boolean(data.isSelected);
  let borderColor = isSelected ? '#818cf8' : '#475569';
  if (!isSelected) {
    if (data.status === 'SUCCESS') borderColor = '#10b981';
    if (data.status === 'FAILED') borderColor = '#f43f5e';
    if (data.status === 'SKIPPED') borderColor = '#fbbf24';
    if (data.status === 'RUNNING') borderColor = '#38bdf8';
  }

  const boxShadow = isSelected
    ? '0 0 24px rgba(99, 102, 241, 0.65), inset 0 0 16px rgba(99, 102, 241, 0.15)'
    : 'none';

  return (
    <div
      onClick={(e) => {
        e.stopPropagation();
        data.onSelectAction?.(data.rawActionId, data.rawExecutionData);
      }}
      style={{
        background: isSelected ? 'rgba(30, 41, 59, 0.8)' : 'rgba(15, 23, 42, 0.45)',
        border: isSelected ? '2px solid #818cf8' : `2px dashed ${borderColor}`,
        borderRadius: '12px',
        padding: '16px',
        minWidth: '350px',
        width: '100%',
        height: '100%',
        boxSizing: 'border-box',
        boxShadow,
        cursor: 'pointer',
        transition: 'all 0.25s ease'
      }}
    >
      <Handle type="target" position={Position.Top} id="ctrl_target" style={{ opacity: 0 }} />
      <div
        style={{
          color: borderColor,
          fontWeight: 'bold',
          marginBottom: '16px',
          borderBottom: `1px solid ${borderColor}40`,
          paddingBottom: '8px',
          fontSize: '1rem',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '8px'
        }}
      >
        <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {isSelected && (
            <span
              style={{
                fontSize: '0.7rem',
                padding: '2px 8px',
                background: 'rgba(99, 102, 241, 0.35)',
                color: '#c7d2fe',
                border: '1px solid rgba(129, 140, 248, 0.6)',
                borderRadius: '4px',
                fontWeight: 700,
                letterSpacing: '0.03em'
              }}
            >
              ★ ĐANG CHỌN
            </span>
          )}
          {data.label}
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {data.hasFailedStep && (
            <span
              style={{
                fontSize: '0.72rem',
                padding: '2px 8px',
                background: 'rgba(244, 63, 94, 0.15)',
                color: '#fb7185',
                border: '1px solid rgba(244, 63, 94, 0.35)',
                borderRadius: '4px',
                fontWeight: 600
              }}
            >
              Lỗi tại Bước {data.failedStepOrder ? `#${data.failedStepOrder}` : ''}
            </span>
          )}
          {data.status && (
            <span
              style={{
                fontSize: '0.72rem',
                padding: '3px 8px',
                background: 'rgba(255,255,255,0.08)',
                borderRadius: '4px',
                fontWeight: 600
              }}
            >
              {data.status} {data.duration !== undefined ? `(${data.duration}ms)` : ''}
            </span>
          )}
        </div>
      </div>

      {/* Chỉ hiển thị banner lỗi tại Action nếu lỗi cấp Action (ví dụ Assertion failed) và KHÔNG có step nào bị lỗi (tránh trùng lặp) */}
      {!data.hasFailedStep && data.errorMessage && (
        <div
          style={{
            color: '#fb7185',
            fontSize: '0.78rem',
            marginBottom: '14px',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.3)',
            padding: '8px 12px',
            borderRadius: '6px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center'
          }}
        >
          <span
            style={{
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
              maxWidth: '240px'
            }}
            title={data.errorMessage}
          >
            ⚠ {data.errorMessage}
          </span>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              data.onOpenErrorModal?.({
                title: data.label,
                errorMessage: data.errorMessage
              });
            }}
            style={{
              background: 'rgba(244, 63, 94, 0.25)',
              border: 'none',
              color: '#fff',
              fontSize: '0.7rem',
              padding: '2px 8px',
              borderRadius: '4px',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              marginLeft: '8px',
              display: 'flex',
              alignItems: 'center',
              gap: '3px'
            }}
          >
            Chi tiết ↗
          </button>
        </div>
      )}
      <Handle type="source" position={Position.Bottom} id="ctrl_source" style={{ opacity: 0 }} />
    </div>
  );
};

const StepNode = ({ data }: any) => {
  let borderColor = '#475569';
  let boxShadow = '0 4px 6px -1px rgba(0, 0, 0, 0.4)';

  if (data.status === 'SUCCESS') {
    borderColor = '#10b981';
    boxShadow = '0 0 12px rgba(16, 185, 129, 0.3)';
  } else if (data.status === 'FAILED') {
    borderColor = '#f43f5e';
    boxShadow = '0 0 12px rgba(244, 63, 94, 0.35)';
  } else if (data.status === 'SKIPPED') {
    borderColor = '#fbbf24';
    boxShadow = '0 0 12px rgba(251, 191, 36, 0.3)';
  } else if (data.status === 'RUNNING') {
    borderColor = '#38bdf8';
    boxShadow = '0 0 12px rgba(56, 189, 248, 0.5)';
  }

  return (
    <div
      onClick={(e) => {
        e.stopPropagation();
        data.onSelectAction?.(data.parentActionId, data.parentExecutionData);
      }}
      style={{
        background: '#1e293b',
        border: `2px solid ${borderColor}`,
        borderRadius: '8px',
        padding: '8px 12px',
        width: `${STEP_WIDTH}px`,
        boxSizing: 'border-box',
        color: '#f8fafc',
        boxShadow,
        cursor: 'pointer',
        transition: 'all 0.2s ease'
      }}
    >
      <Handle type="target" position={Position.Top} id="ctrl_target" style={{ background: borderColor, border: 'none' }} />
      <div
        style={{
          fontWeight: 600,
          fontSize: '0.82rem',
          color: borderColor,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}
      >
        <span
          style={{
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
            maxWidth: '210px'
          }}
          title={data.label}
        >
          {data.label}
        </span>
        {data.status && (
          <span
            style={{
              fontSize: '0.68rem',
              padding: '2px 6px',
              background: 'rgba(255,255,255,0.1)',
              borderRadius: '4px',
              whiteSpace: 'nowrap'
            }}
          >
            {data.duration !== undefined ? `${data.duration}ms` : data.status}
          </span>
        )}
      </div>

      {data.errorMessage && (
        <div
          style={{
            color: '#fb7185',
            fontSize: '0.74rem',
            marginTop: '6px',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.25)',
            padding: '5px 8px',
            borderRadius: '4px',
            borderLeft: '3px solid #fb7185'
          }}
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '2px'
            }}
          >
            <span style={{ fontWeight: 600, fontSize: '0.68rem', color: '#fda4af' }}>
              ⚠ {data.errorCode ? `Lỗi (${data.errorCode})` : 'Lỗi thực thi'}
            </span>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                data.onOpenErrorModal?.({
                  title: data.label,
                  errorCode: data.errorCode,
                  errorMessage: data.errorMessage
                });
              }}
              style={{
                background: 'rgba(244, 63, 94, 0.25)',
                border: 'none',
                color: '#fff',
                fontSize: '0.65rem',
                padding: '1px 6px',
                borderRadius: '3px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '2px'
              }}
            >
              Chi tiết ↗
            </button>
          </div>
          <div
            title={data.errorMessage}
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.7rem',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              lineHeight: '1.25',
              wordBreak: 'break-all'
            }}
          >
            {data.errorMessage}
          </div>
        </div>
      )}
      <Handle type="source" position={Position.Bottom} id="ctrl_source" style={{ background: borderColor, border: 'none' }} />
    </div>
  );
};

const nodeTypes = {
  customGroup: ActionGroupNode,
  customStep: StepNode,
};

// --- Dagre Layout ---

const getLayoutedElements = (nodes: Node[], edges: Edge[], direction = 'TB') => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  dagreGraph.setGraph({ rankdir: direction, ranksep: RANK_SEP, nodesep: NODE_SEP });

  // Đăng ký kích thước thực tế của từng Step Node vào dagre
  nodes.filter((n) => n.type === 'customStep').forEach((node) => {
    const hasError = !!node.data?.errorMessage;
    const nodeHeight = hasError ? STEP_ERROR_HEIGHT : STEP_NORMAL_HEIGHT;
    dagreGraph.setNode(node.id, { width: STEP_WIDTH, height: nodeHeight });
  });

  edges.filter((e) => !e.id.includes('group_')).forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  const groupBounds: Record<string, { minX: number; minY: number; maxX: number; maxY: number }> = {};

  // Tính vị trí tuyệt đối của các Step và tính toán biên bao ngoài cho từng Action Group
  nodes.forEach((node) => {
    if (node.type === 'customGroup') return;
    const nodeWithPosition = dagreGraph.node(node.id);
    if (!nodeWithPosition) return;

    const hasError = !!node.data?.errorMessage;
    const nodeHeight = hasError ? STEP_ERROR_HEIGHT : STEP_NORMAL_HEIGHT;

    node.targetPosition = Position.Top;
    node.sourcePosition = Position.Bottom;
    const x = nodeWithPosition.x - STEP_WIDTH / 2;
    const y = nodeWithPosition.y - nodeHeight / 2;
    node.position = { x, y };

    if (node.parentId) {
      if (!groupBounds[node.parentId]) {
        groupBounds[node.parentId] = { minX: x, minY: y, maxX: x + STEP_WIDTH, maxY: y + nodeHeight };
      } else {
        groupBounds[node.parentId].minX = Math.min(groupBounds[node.parentId].minX, x);
        groupBounds[node.parentId].minY = Math.min(groupBounds[node.parentId].minY, y);
        groupBounds[node.parentId].maxX = Math.max(groupBounds[node.parentId].maxX, x + STEP_WIDTH);
        groupBounds[node.parentId].maxY = Math.max(groupBounds[node.parentId].maxY, y + nodeHeight);
      }
    }
  });

  // Định vị trí và kích thước hoàn hảo cho Group nodes để bao trọn các Step và header
  nodes.forEach((node) => {
    if (node.type === 'customGroup') {
      const bounds = groupBounds[node.id];
      if (bounds) {
        const paddingX = 35;
        const hasActionLevelError = !node.data?.hasFailedStep && !!node.data?.errorMessage;
        const paddingYTop = hasActionLevelError ? 130 : 70;
        const paddingYBottom = 35;

        node.position = { x: bounds.minX - paddingX, y: bounds.minY - paddingYTop };
        node.style = {
          width: bounds.maxX - bounds.minX + paddingX * 2,
          height: bounds.maxY - bounds.minY + paddingYTop + paddingYBottom,
        };
      } else {
        // Trường hợp Action không có Step
        node.position = { x: 0, y: 0 };
        node.style = { width: 380, height: 100 };
      }
    }
  });

  // Điều chỉnh vị trí của các Step Node thành toạ độ tương đối (relative) so với Action Group cha
  nodes.forEach((node) => {
    if (node.parentId && groupBounds[node.parentId]) {
      const pNode = nodes.find((n) => n.id === node.parentId);
      if (pNode) {
        node.position.x -= pNode.position.x;
        node.position.y -= pNode.position.y;
      }
    }
  });

  return { nodes, edges };
};

// --- Modal hiển thị chi tiết lỗi ---

const ErrorDetailModal: React.FC<{
  data: ErrorModalData;
  onClose: () => void;
}> = ({ data, onClose }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(data.errorMessage);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: 'rgba(11, 17, 32, 0.85)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1000,
        padding: '24px'
      }}
      onClick={onClose}
    >
      <div
        style={{
          background: '#1e293b',
          border: '1px solid rgba(244, 63, 94, 0.4)',
          borderRadius: '12px',
          maxWidth: '680px',
          width: '100%',
          maxHeight: '85vh',
          display: 'flex',
          flexDirection: 'column',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7), 0 0 25px rgba(244, 63, 94, 0.15)',
          overflow: 'hidden'
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid #334155',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: 'rgba(244, 63, 94, 0.08)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <AlertTriangle size={18} color="#f43f5e" />
            <h3 style={{ margin: 0, fontSize: '0.98rem', color: '#f8fafc', fontWeight: 600 }}>
              Chi Tiết Lỗi: {data.title}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              padding: '4px',
              display: 'flex',
              alignItems: 'center',
              borderRadius: '4px'
            }}
          >
            <X size={18} />
          </button>
        </div>

        {/* Modal Body */}
        <div style={{ padding: '20px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {data.errorCode && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.85rem' }}>
              <span style={{ color: '#94a3b8' }}>Mã lỗi:</span>
              <span
                style={{
                  color: '#fda4af',
                  fontFamily: 'var(--font-mono, monospace)',
                  background: 'rgba(244, 63, 94, 0.15)',
                  padding: '2px 8px',
                  borderRadius: '4px',
                  fontWeight: 600
                }}
              >
                {data.errorCode}
              </span>
            </div>
          )}

          <div>
            <div style={{ fontSize: '0.82rem', color: '#94a3b8', marginBottom: '8px', fontWeight: 600 }}>
              Thông điệp lỗi chi tiết (Error Trace):
            </div>
            <pre
              style={{
                margin: 0,
                padding: '14px 16px',
                background: '#0b1120',
                borderRadius: '8px',
                border: '1px solid rgba(244, 63, 94, 0.25)',
                color: '#fb7185',
                fontSize: '0.8rem',
                fontFamily: 'var(--font-mono, monospace)',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-all',
                maxHeight: '380px',
                overflowY: 'auto',
                lineHeight: '1.4'
              }}
            >
              {data.errorMessage}
            </pre>
          </div>
        </div>

        {/* Modal Footer */}
        <div
          style={{
            padding: '12px 20px',
            borderTop: '1px solid #334155',
            display: 'flex',
            justifyContent: 'flex-end',
            gap: '10px',
            background: '#131d2e'
          }}
        >
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleCopy}
            style={{ fontSize: '0.8rem', padding: '6px 14px', display: 'flex', alignItems: 'center', gap: '6px' }}
          >
            {copied ? <Check size={14} color="#34d399" /> : <Copy size={14} />}
            <span>{copied ? 'Đã sao chép!' : 'Sao Chép Lỗi'}</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={onClose}
            style={{ fontSize: '0.8rem', padding: '6px 16px' }}
          >
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
};

// --- LayoutFlow Component ---

interface LayoutFlowProps {
  parsedBlueprint: any;
  actionResults: ActionResult[];
  selectedActionId?: string | null;
  onSelectAction?: (actionId: string, actionResult?: ActionResult) => void;
  onOpenErrorModal: (modalData: ErrorModalData) => void;
}

const LayoutFlow: React.FC<LayoutFlowProps> = ({
  parsedBlueprint,
  actionResults,
  selectedActionId,
  onSelectAction,
  onOpenErrorModal
}) => {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const { fitView } = useReactFlow();

  useEffect(() => {
    if (!parsedBlueprint || !parsedBlueprint.process_nodes) return;

    const newNodes: Node[] = [];
    const newEdges: Edge[] = [];

    const actionResultMap: Record<string, ActionResult> = {};
    if (actionResults) {
      actionResults.forEach((ar: ActionResult) => {
        actionResultMap[ar.action_name] = ar;
        if (ar.action_id) {
          actionResultMap[ar.action_id] = ar;
        }
      });
    }

    let lastStepId: string | null = null;
    let lastActionId: string | null = null;

    parsedBlueprint.process_nodes.forEach((actionNode: any, actionIndex: number) => {
      const actionId = `group_${actionIndex}`;
      const actionName = actionNode.name || actionNode.action_id;

      const executionData = actionResultMap[actionName] || actionResultMap[actionNode.action_id];
      const status = executionData ? executionData.status : 'PENDING';
      const duration = executionData ? executionData.duration_ms : undefined;
      const errorMessage = executionData ? executionData.error_message : undefined;

      const isSelected = Boolean(
        selectedActionId &&
        (selectedActionId === actionName ||
         selectedActionId === actionNode.action_id ||
         selectedActionId === actionId ||
         (executionData && (
           selectedActionId === executionData.id ||
           selectedActionId === executionData.action_id ||
           selectedActionId === executionData.action_name
         )))
      );

      // Kiểm tra xem action có step nào bị FAILED hay không
      let hasFailedStep = false;
      let failedStepOrder: number | null = null;
      let failedStepName: string | null = null;

      if (executionData && executionData.step_results) {
        const failedSr = executionData.step_results.find((sr: StepResult) => sr.status === 'FAILED');
        if (failedSr) {
          hasFailedStep = true;
          failedStepOrder = failedSr.step_order;
          failedStepName = failedSr.step_id.split('/').pop() || null;
        }
      }

      // Parent Action Group Node
      newNodes.push({
        id: actionId,
        position: { x: 0, y: 0 },
        data: {
          label: `Action: ${actionName}`,
          status,
          duration,
          errorMessage,
          hasFailedStep,
          failedStepOrder,
          failedStepName,
          isSelected,
          rawActionId: actionName || actionNode.action_id,
          rawExecutionData: executionData,
          onSelectAction,
          onOpenErrorModal
        },
        type: 'customGroup',
      });

      // Link groups together for high-level structure
      if (lastActionId) {
        newEdges.push({
          id: `e_group_${lastActionId}_${actionId}`,
          source: lastActionId,
          target: actionId,
          type: 'straight',
          style: { stroke: 'transparent' },
        });
      }
      lastActionId = actionId;

      const steps = actionNode.parsed_action?.steps || [];

      // Map step results
      const stepResultMap: Record<string, StepResult> = {};
      if (executionData && executionData.step_results) {
        executionData.step_results.forEach((sr: StepResult) => {
          stepResultMap[sr.step_id] = sr;
          if (sr.step_order !== undefined) {
            stepResultMap[`order_${sr.step_order}`] = sr;
          }
        });
      }

      let previousLocalStepId: string | null = null;

      steps.forEach((step: any, stepIndex: number) => {
        const stepId = `step_${actionIndex}_${stepIndex}`;
        const stepLabel = step.step_id.split('/').pop();

        const stepOrder = step.step_order || (stepIndex + 1);
        const expectedStepLogId = `step_${stepOrder}`;
        const srData =
          stepResultMap[expectedStepLogId] ||
          stepResultMap[`order_${stepOrder}`] ||
          stepResultMap[step.step_id] ||
          Object.values(stepResultMap).find((sr) => sr.step_order === stepOrder);

        const stepStatus = srData ? srData.status : 'PENDING';
        const stepDuration = srData ? srData.duration_ms : undefined;
        const stepError = srData ? srData.error_message : undefined;
        const stepErrorCode = srData ? srData.error_code : undefined;

        newNodes.push({
          id: stepId,
          parentId: actionId,
          position: { x: 0, y: 0 },
          data: {
            label: `${stepOrder}. ${stepLabel}`,
            status: stepStatus,
            duration: stepDuration,
            errorMessage: stepError,
            errorCode: stepErrorCode,
            parentActionId: actionName || actionNode.action_id,
            parentExecutionData: executionData,
            onSelectAction,
            onOpenErrorModal
          },
          type: 'customStep',
          extent: 'parent',
        });

        // Connect sequence of steps
        const edgeColor = srData
          ? stepStatus === 'SUCCESS'
            ? '#10b981'
            : stepStatus === 'FAILED'
            ? '#f43f5e'
            : '#38bdf8'
          : '#475569';

        if (previousLocalStepId) {
          newEdges.push({
            id: `e_${previousLocalStepId}_${stepId}`,
            source: previousLocalStepId,
            target: stepId,
            sourceHandle: 'ctrl_source',
            targetHandle: 'ctrl_target',
            style: { stroke: edgeColor, strokeWidth: srData ? 3 : 2 },
            animated: stepStatus === 'RUNNING',
            markerEnd: { type: MarkerType.ArrowClosed, width: 15, height: 15, color: edgeColor },
          });
        } else if (lastStepId) {
          newEdges.push({
            id: `e_${lastStepId}_${stepId}`,
            source: lastStepId,
            target: stepId,
            sourceHandle: 'ctrl_source',
            targetHandle: 'ctrl_target',
            style: { stroke: edgeColor, strokeWidth: srData ? 3 : 2 },
            animated: stepStatus === 'RUNNING',
            markerEnd: { type: MarkerType.ArrowClosed, width: 15, height: 15, color: edgeColor },
          });
        }

        previousLocalStepId = stepId;
        lastStepId = stepId;
      });
    });

    const { nodes: layoutedNodes, edges: layoutedEdges } = getLayoutedElements(newNodes, newEdges);
    setNodes(layoutedNodes);
    setEdges(layoutedEdges);

    window.setTimeout(() => {
      fitView({ padding: 0.15 });
    }, 100);
  }, [parsedBlueprint, actionResults, selectedActionId, onSelectAction, onOpenErrorModal]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      fitView
      attributionPosition="bottom-right"
      colorMode="dark"
    >
      <Background color="#334155" gap={16} />
      <Controls />
    </ReactFlow>
  );
};

export const ExecutionFlowVisualizer: React.FC<ExecutionFlowVisualizerProps> = ({
  parsedBlueprint,
  actionResults,
  selectedActionId,
  onSelectAction,
}) => {
  const [activeErrorModal, setActiveErrorModal] = useState<ErrorModalData | null>(null);

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        minHeight: '600px',
        background: '#0b1120',
        borderRadius: '10px',
        border: '1px solid #1e293b',
        overflow: 'hidden'
      }}
    >
      <ReactFlowProvider>
        <LayoutFlow
          parsedBlueprint={parsedBlueprint}
          actionResults={actionResults}
          selectedActionId={selectedActionId}
          onSelectAction={onSelectAction}
          onOpenErrorModal={(err) => setActiveErrorModal(err)}
        />
      </ReactFlowProvider>

      {activeErrorModal && (
        <ErrorDetailModal
          data={activeErrorModal}
          onClose={() => setActiveErrorModal(null)}
        />
      )}
    </div>
  );
};
