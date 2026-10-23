import React, { useEffect } from 'react';
import { ReactFlow, Controls, Background, MiniMap, Node, Edge, Handle, Position, useNodesState, useEdgesState, useReactFlow, ReactFlowProvider, MarkerType } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import * as yaml from 'js-yaml';
import dagre from 'dagre';

interface YamlVisualizerProps {
  code: string;
  mode: 'action' | 'blueprint';
}

// --- Custom Nodes ---

const BaseNode = ({ title, color, children, target, source }: any) => (
  <div style={{ background: '#1e293b', border: `1px solid ${color}`, borderRadius: '8px', padding: '12px', minWidth: '280px', color: '#f8fafc', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.5)' }}>
    {target && <Handle type="target" position={Position.Top} id="ctrl_target" style={{ background: color, border: 'none' }} />}
    
    <div style={{ fontWeight: 600, borderBottom: '1px solid #334155', paddingBottom: '8px', marginBottom: '8px', color: color, display: 'flex', alignItems: 'center', gap: '6px' }}>
      {title}
    </div>
    <div style={{ fontSize: '0.8rem', display: 'flex', flexDirection: 'column', gap: '8px' }}>
      {children}
    </div>
    
    {source && <Handle type="source" position={Position.Bottom} id="ctrl_source" style={{ background: color, border: 'none' }} />}
  </div>
);

const InputNode = ({ data }: any) => (
  <BaseNode title="Inputs" color="#6366f1" source>
    <Handle type="source" position={Position.Right} id="var_source" style={{ background: '#6366f1', border: 'none', right: -5 }} />
    {data.items?.length > 0 ? (
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
        {data.items.map((item: string, i: number) => (
          <span key={i} style={{ background: 'rgba(99, 102, 241, 0.2)', color: '#a5b4fc', padding: '2px 8px', borderRadius: '4px', fontFamily: 'monospace' }}>{item}</span>
        ))}
      </div>
    ) : (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No inputs defined</span>
    )}
  </BaseNode>
);

const OutputNode = ({ data }: any) => (
  <BaseNode title="Outputs" color="#10b981" target>
    <Handle type="target" position={Position.Left} id="var_target" style={{ background: '#10b981', border: 'none', left: -5 }} />
    {data.items?.length > 0 ? (
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
        {data.items.map((item: string, i: number) => (
          <span key={i} style={{ background: 'rgba(16, 185, 129, 0.2)', color: '#6ee7b7', padding: '2px 8px', borderRadius: '4px', fontFamily: 'monospace' }}>{item}</span>
        ))}
      </div>
    ) : (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No outputs defined</span>
    )}
  </BaseNode>
);

const MockOutputNode = ({ data }: any) => (
  <BaseNode title="Mock Outputs" color="#f59e0b" target source>
    <Handle type="target" position={Position.Left} id="ctrl_target" style={{ background: '#f59e0b', border: 'none', left: -5 }} />
    <Handle type="source" position={Position.Right} id="var_source" style={{ background: '#f59e0b', border: 'none', right: -5, top: '50%' }} />
    {data.mocks && Object.keys(data.mocks).length > 0 ? (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        {Object.entries(data.mocks).map(([k, v]: [string, any], i: number) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', background: 'rgba(245, 158, 11, 0.1)', padding: '2px 6px', borderRadius: '4px', fontSize: '0.8rem' }}>
            <span style={{ color: '#fcd34d' }}>{k}</span>
            <span style={{ color: '#fef3c7', fontFamily: 'monospace', maxWidth: '150px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={String(v)}>{String(v)}</span>
          </div>
        ))}
      </div>
    ) : (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No mock data</span>
    )}
  </BaseNode>
);

const StepNode = ({ data }: any) => (
  <BaseNode title={data.label} color="#38bdf8" target source>
    <Handle type="target" position={Position.Left} id="var_target" style={{ background: '#38bdf8', border: 'none', left: -5, top: '25%' }} />
    {data.assignTo && <Handle type="source" position={Position.Right} id="var_source" style={{ background: '#c4b5fd', border: 'none', right: -5, top: '75%' }} />}
    
    {data.withParams && data.withParams.length > 0 && (
      <div>
        <div style={{ color: '#94a3b8', marginBottom: '4px', fontSize: '0.75rem', textTransform: 'uppercase' }}>Parameters (with)</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          {data.withParams.map((p: any, i: number) => (
            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', background: '#0f172a', padding: '4px 8px', borderRadius: '4px' }}>
              <span style={{ color: '#38bdf8' }}>{p.key}</span>
              <span style={{ color: '#bae6fd', fontFamily: 'monospace', maxWidth: '150px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={p.value}>{p.value}</span>
            </div>
          ))}
        </div>
      </div>
    )}
    {data.assignTo && (
      <div style={{ marginTop: '8px', paddingTop: '8px', borderTop: '1px dashed #334155' }}>
        <div style={{ color: '#94a3b8', marginBottom: '4px', fontSize: '0.75rem', textTransform: 'uppercase' }}>Assigns To</div>
        <div style={{ background: 'rgba(139, 92, 246, 0.15)', color: '#c4b5fd', padding: '4px 8px', borderRadius: '4px', fontFamily: 'monospace', border: '1px solid rgba(139, 92, 246, 0.3)' }}>
          {data.assignTo}
        </div>
      </div>
    )}
    {!data.withParams?.length && !data.assignTo && (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No parameters</span>
    )}
  </BaseNode>
);

const AssertionNode = ({ data }: any) => (
  <BaseNode title="Assertions (Condition Check)" color="#14b8a6" target source={false}>
    <Handle type="target" position={Position.Left} id="var_target" style={{ background: '#14b8a6', border: 'none', left: -5 }} />
    {data.assertions?.length > 0 ? (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        {data.assertions.map((a: any, i: number) => {
          const conditions = Array.isArray(a.that) ? a.that : (a.that ? [a.that] : []);
          return (
            <div key={i} style={{ background: 'rgba(20, 184, 166, 0.1)', borderLeft: '2px solid #14b8a6', padding: '6px 8px', borderRadius: '0 4px 4px 0' }}>
              <div style={{ fontSize: '0.7rem', color: '#5eead4', marginBottom: '2px', fontWeight: 600 }}>MUST BE TRUE:</div>
              <div style={{ color: '#ccfbf1', fontFamily: 'monospace', marginBottom: '6px', background: 'rgba(0,0,0,0.2)', padding: '4px', borderRadius: '4px' }}>
                {conditions.map((t: string, j: number) => <div key={j}>{t}</div>)}
              </div>
              {a.fail_msg && (
                <>
                  <div style={{ fontSize: '0.7rem', color: '#fb923c', marginBottom: '2px', fontWeight: 600 }}>IF FALSE:</div>
                  <div style={{ color: '#fed7aa', fontSize: '0.75rem', fontStyle: 'italic' }}>⚠ {a.fail_msg}</div>
                </>
              )}
            </div>
          );
        })}
      </div>
    ) : (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No assertions</span>
    )}
  </BaseNode>
);

const ActionBlueprintNode = ({ data }: any) => (
  <BaseNode title={data.label} color="#8b5cf6" target source>
    <Handle type="target" position={Position.Left} id="var_target" style={{ background: '#8b5cf6', border: 'none', left: -5, top: '25%' }} />
    {data.mapping && data.mapping.length > 0 && (
      <div>
        <div style={{ color: '#94a3b8', marginBottom: '4px', fontSize: '0.75rem', textTransform: 'uppercase' }}>Data Mapping</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          {data.mapping.map((p: any, i: number) => (
            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', background: '#0f172a', padding: '4px 8px', borderRadius: '4px' }}>
              <span style={{ color: '#a5b4fc' }}>{p.key}</span>
              <span style={{ color: '#ddd6fe', fontFamily: 'monospace', maxWidth: '150px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={p.value}>{p.value}</span>
            </div>
          ))}
        </div>
      </div>
    )}
    {!data.mapping?.length && (
      <span style={{ color: '#64748b', fontStyle: 'italic' }}>No mapping</span>
    )}
  </BaseNode>
);

const nodeTypes = {
  customInput: InputNode,
  customOutput: OutputNode,
  customStep: StepNode,
  customAssertion: AssertionNode,
  customAction: ActionBlueprintNode,
  customMockOutput: MockOutputNode,
};

// --- Dagre Layout ---

const getLayoutedElements = (nodes: Node[], edges: Edge[], direction = 'TB') => {
  if (nodes.length === 0) return { nodes: [], edges: [] };

  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  dagreGraph.setGraph({ rankdir: direction, ranksep: 60, nodesep: 150 });

  const validNodeIds = new Set(nodes.map((n) => n.id));

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: 300, height: 120 });
  });

  const validEdges: Edge[] = [];
  edges.forEach((edge) => {
    if (validNodeIds.has(edge.source) && validNodeIds.has(edge.target)) {
      dagreGraph.setEdge(edge.source, edge.target);
      validEdges.push(edge);
    }
  });

  try {
    dagre.layout(dagreGraph);
  } catch (err) {
    console.warn('Dagre layout calculation skipped:', err);
    return { nodes, edges: validEdges };
  }

  nodes.forEach((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    if (!nodeWithPosition) return node;

    node.targetPosition = Position.Top;
    node.sourcePosition = Position.Bottom;

    node.position = {
      x: (nodeWithPosition.x || 0) - 300 / 2,
      y: (nodeWithPosition.y || 0) - 120 / 2,
    };
    return node;
  });

  return { nodes, edges: validEdges };
};

// --- Logic ---

const LayoutFlow = ({ code, mode }: any) => {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const { fitView } = useReactFlow();
  const debounceTimerRef = React.useRef<any>(null);

  useEffect(() => {
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    debounceTimerRef.current = setTimeout(() => {
      let parsed: any = null;
      try {
        parsed = yaml.load(code);
      } catch {
        // Cú pháp YAML đang gõ dở -> giữ nguyên flow hiện tại, không vẽ lại
        return;
      }

      if (!parsed || typeof parsed !== 'object') {
        return;
      }

      // Kiểm tra tính hoàn thiện cơ bản của kịch bản trước khi vẽ lại flow:
      // Khi người dùng đang gõ dở (vd mới gõ dấu - hoặc chưa có tên/id), không vẽ lại
      if (mode === 'blueprint') {
        if (!parsed.blueprint_id || !parsed.actions || typeof parsed.actions !== 'object') {
          return;
        }
        const phases = Array.isArray(parsed.actions) ? [parsed.actions] : Object.values(parsed.actions);
        const hasIncompleteItem = phases.some((phase: any) =>
          Array.isArray(phase) && phase.some((item) => !item || typeof item !== 'object' || (!item.name && !item.action_id))
        );
        if (hasIncompleteItem) {
          // Chưa thành 1 blueprint hoàn chỉnh -> giữ nguyên flow cũ
          return;
        }
      } else if (mode === 'action') {
        if (!parsed.action_id || !parsed.steps || !Array.isArray(parsed.steps)) {
          return;
        }
        const hasIncompleteStep = parsed.steps.some(
          (step: any) => !step || typeof step !== 'object' || !step.step_id
        );
        if (hasIncompleteStep) {
          // Chưa thành 1 action hoàn chỉnh -> giữ nguyên flow cũ
          return;
        }
      }

      try {
        const newNodes: Node[] = [];
        const newEdges: Edge[] = [];
        const assignMap: Record<string, string> = {}; // Tracks variableName -> producerNodeId

        if (mode === 'action') {
          // 1. Inputs
          const rawInputs = Array.isArray(parsed.inputs)
            ? parsed.inputs.filter((inp: any) => typeof inp === 'string' && inp.trim())
            : [];

          if (rawInputs.length > 0) {
            newNodes.push({ id: 'inputs', position: { x: 0, y: 0 }, data: { items: rawInputs }, type: 'customInput' });
          rawInputs.forEach((inp: string) => { assignMap[inp] = 'inputs'; });
        }

        let lastId = rawInputs.length > 0 ? 'inputs' : '';

        // 2. Steps
        if (parsed.steps && Array.isArray(parsed.steps)) {
          parsed.steps.forEach((step: any, index: number) => {
            if (!step || typeof step !== 'object') return; // Ignore incomplete step item

            const stepId = `step_${index}`;
            const label = typeof step.step_id === 'string' && step.step_id.trim()
              ? step.step_id.split('/').pop()
              : `Step ${index + 1}`;
            const withParams = step.with && typeof step.with === 'object'
              ? Object.entries(step.with).map(([k, v]) => ({ key: k, value: String(v ?? '') }))
              : [];
            const assignTo = typeof step.assign_to === 'string'
              ? step.assign_to
              : typeof step.register === 'string'
                ? step.register
                : '';

            newNodes.push({ id: stepId, position: { x: 0, y: 0 }, data: { label, withParams, assignTo }, type: 'customStep' });
            
            // Control flow edge
            if (lastId) {
              newEdges.push({ id: `e_ctrl_${lastId}_${stepId}`, source: lastId, target: stepId, sourceHandle: 'ctrl_source', targetHandle: 'ctrl_target', style: { stroke: '#475569', strokeWidth: 2 } });
            }

            // Data flow edges (from dependencies)
            withParams.forEach((param) => {
              const match = param.value.match(/{{?\s*(?:inputs\.|steps\.)?([a-zA-Z0-9_]+)/);
              if (match && match[1]) {
                const varName = match[1];
                if (assignMap[varName]) {
                  newEdges.push({
                    id: `e_data_${assignMap[varName]}_${stepId}_${varName}`,
                    source: assignMap[varName],
                    target: stepId,
                    sourceHandle: 'var_source',
                    targetHandle: 'var_target',
                    type: 'smoothstep',
                    animated: true,
                    style: { stroke: '#8b5cf6', strokeWidth: 2, strokeDasharray: '5,5' }
                  });
                }
              }
            });

            if (assignTo) {
              assignMap[assignTo] = stepId;
            }
            lastId = stepId;
          });
        }

        // 3. Assertions
        if (parsed.assertions && Array.isArray(parsed.assertions)) {
          const validAssertions = parsed.assertions.filter((a: any) => a && typeof a === 'object');
          if (validAssertions.length > 0) {
            newNodes.push({ id: 'assertions', position: { x: 0, y: 0 }, data: { assertions: validAssertions }, type: 'customAssertion' });
            if (lastId) {
              newEdges.push({ id: `e_ctrl_${lastId}_assertions`, source: lastId, target: 'assertions', sourceHandle: 'ctrl_source', targetHandle: 'ctrl_target', style: { stroke: '#475569', strokeWidth: 2 } });
            }
            
            validAssertions.forEach((a: any) => {
              if (a.that) {
                 const conditions = Array.isArray(a.that) ? a.that.filter(Boolean) : [a.that];
                 conditions.forEach((thatStr: any) => {
                    if (typeof thatStr !== 'string') return;
                    const match = thatStr.match(/([a-zA-Z0-9_]+)/);
                    if (match && match[1]) {
                       const varName = match[1];
                       if (assignMap[varName]) {
                          newEdges.push({
                            id: `e_data_${assignMap[varName]}_assertions_${varName}`,
                            source: assignMap[varName],
                            target: 'assertions',
                            sourceHandle: 'var_source',
                            targetHandle: 'var_target',
                            type: 'smoothstep',
                            animated: true,
                            style: { stroke: '#14b8a6', strokeWidth: 2, strokeDasharray: '5,5' }
                          });
                       }
                       if (parsed.mock_outputs && typeof parsed.mock_outputs === 'object' && parsed.mock_outputs[varName] !== undefined) {
                          newEdges.push({
                            id: `e_data_mock_assertions_${varName}`,
                            source: 'mock_outputs',
                            target: 'assertions',
                            sourceHandle: 'var_source',
                            targetHandle: 'var_target',
                            type: 'smoothstep',
                            animated: true,
                            label: 'dry-run',
                            style: { stroke: '#f59e0b', strokeWidth: 2, strokeDasharray: '5,5' },
                            labelStyle: { fill: '#fcd34d', fontWeight: 700, fontSize: 10, background: '#0b1120' }
                          });
                       }
                    }
                 });
              }
            });
            
            lastId = 'assertions';
          }
        }

        // 4. Outputs
        const rawOutputs = Array.isArray(parsed.outputs)
          ? parsed.outputs.filter((out: any) => typeof out === 'string' && out.trim())
          : [];

        if (rawOutputs.length > 0) {
          newNodes.push({ id: 'outputs', position: { x: 0, y: 0 }, data: { items: rawOutputs }, type: 'customOutput' });
          if (lastId) {
            newEdges.push({ id: `e_ctrl_${lastId}_outputs`, source: lastId, target: 'outputs', sourceHandle: 'ctrl_source', targetHandle: 'ctrl_target', style: { stroke: '#475569', strokeWidth: 2 } });
          }
        }
        
        // 5. Mock Outputs
        if (parsed.mock_outputs && typeof parsed.mock_outputs === 'object') {
          newNodes.push({ id: 'mock_outputs', position: { x: 0, y: 0 }, data: { mocks: parsed.mock_outputs }, type: 'customMockOutput' });
          if (lastId) {
            newEdges.push({ id: `e_ctrl_${lastId}_mock_outputs`, source: lastId, target: 'mock_outputs', sourceHandle: 'ctrl_source', targetHandle: 'ctrl_target', style: { stroke: '#475569', strokeWidth: 2, strokeDasharray: '3,3' } });
          }
        }

        if (rawOutputs.length > 0) {
          rawOutputs.forEach((outputVar: string) => {
            if (assignMap[outputVar]) {
              newEdges.push({
                id: `e_data_${assignMap[outputVar]}_outputs_${outputVar}`,
                source: assignMap[outputVar],
                target: 'outputs',
                sourceHandle: 'var_source',
                targetHandle: 'var_target',
                type: 'smoothstep',
                animated: true,
                style: { stroke: '#8b5cf6', strokeWidth: 2, strokeDasharray: '5,5' }
              });
            }
            if (parsed.mock_outputs && typeof parsed.mock_outputs === 'object' && parsed.mock_outputs[outputVar] !== undefined) {
              newEdges.push({
                id: `e_data_mock_outputs_${outputVar}`,
                source: 'mock_outputs',
                target: 'outputs',
                sourceHandle: 'var_source',
                targetHandle: 'var_target',
                type: 'smoothstep',
                animated: true,
                label: 'dry-run',
                style: { stroke: '#f59e0b', strokeWidth: 2, strokeDasharray: '5,5' },
                labelStyle: { fill: '#fcd34d', fontWeight: 700, fontSize: 10, background: '#0b1120' }
              });
            }
          });
        }

      } else if (mode === 'blueprint') {
        // Blueprint Logic
        const rawBpInputs = Array.isArray(parsed.inputs)
          ? parsed.inputs.filter((i: any) => typeof i === 'string' && i.trim())
          : [];

        if (rawBpInputs.length > 0) {
          newNodes.push({ id: 'bp_inputs', position: { x: 0, y: 0 }, data: { items: rawBpInputs }, type: 'customInput' });
        }

        let lastId = rawBpInputs.length > 0 ? 'bp_inputs' : '';
        let actionsArray: any[] = [];
        
        if (Array.isArray(parsed.actions)) {
          actionsArray = parsed.actions;
        } else if (typeof parsed.actions === 'object' && parsed.actions !== null) {
          Object.values(parsed.actions).forEach((phaseActions: any) => {
            if (Array.isArray(phaseActions)) {
              actionsArray = [...actionsArray, ...phaseActions];
            }
          });
        }

        if (actionsArray.length > 0) {
          actionsArray.forEach((action: any, index: number) => {
            if (!action || typeof action !== 'object') return; // Ignore null / incomplete action during typing

            const actionId = `action_${index}`;
            const label = typeof action.name === 'string' && action.name.trim()
              ? action.name.trim()
              : typeof action.action_id === 'string' && action.action_id.trim()
                ? action.action_id.trim().split('/').pop() || `Action ${index + 1}`
                : `Action ${index + 1}`;

            const mapping = action.data_mapping && typeof action.data_mapping === 'object'
              ? Object.entries(action.data_mapping).map(([k, v]) => ({ key: k, value: String(v ?? '') }))
              : [];
            
            newNodes.push({ id: actionId, position: { x: 0, y: 0 }, data: { label, mapping }, type: 'customAction' });
            if (lastId) {
              newEdges.push({ id: `e_ctrl_${lastId}_${actionId}`, source: lastId, target: actionId, sourceHandle: 'ctrl_source', targetHandle: 'ctrl_target', style: { stroke: '#475569', strokeWidth: 2 } });
            }
            lastId = actionId;
          });
        }
      }

      const edgesWithMarkers = newEdges.map(edge => {
        const isDataFlow = edge.id.startsWith('e_data');
        return {
          ...edge,
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: 15,
            height: 15,
            color: isDataFlow ? '#8b5cf6' : '#475569',
          }
        };
      });

      // Apply layout safely
      const { nodes: layoutedNodes, edges: layoutedEdges } = getLayoutedElements(newNodes, edgesWithMarkers);
      setNodes(layoutedNodes);
      setEdges(layoutedEdges);

      // Auto fit
      window.setTimeout(() => {
        try {
          fitView({ padding: 0.2 });
        } catch {
          // Ignore
        }
      }, 50);
      } catch (err) {
        console.warn('Lỗi khi vẽ sơ đồ (đang gõ dở):', err);
      }
    }, 800);

    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, [code, mode]);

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

// Safe Error Boundary for React Flow
class VisualizerErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: any) {
    console.warn('VisualizerErrorBoundary caught an error:', error);
  }

  componentDidUpdate(prevProps: { children: React.ReactNode }) {
    if (this.state.hasError && prevProps.children !== this.props.children) {
      this.setState({ hasError: false });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#94a3b8', fontSize: '0.85rem' }}>
          Đang cập nhật sơ đồ từ cú pháp YAML...
        </div>
      );
    }
    return this.props.children;
  }
}

export const YamlVisualizer: React.FC<YamlVisualizerProps> = ({ code, mode }) => {
  return (
    <div style={{ width: '100%', height: '100%', minHeight: '500px', background: '#0b1120', borderRadius: '10px', border: '1px solid #1e293b' }}>
      <VisualizerErrorBoundary>
        <ReactFlowProvider>
          <LayoutFlow code={code} mode={mode} />
        </ReactFlowProvider>
      </VisualizerErrorBoundary>
    </div>
  );
};
