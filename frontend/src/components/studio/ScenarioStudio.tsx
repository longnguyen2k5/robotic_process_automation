import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Editor, { Monaco } from '@monaco-editor/react';
import * as yaml from 'js-yaml';
import {
  ArrowLeft,
  CheckCircle2,
  AlertTriangle,
  GitPullRequest,
  History,
  Code2,
  Search,
  Sparkles,
  Layers,
  RefreshCw,
  Plus,
  Copy,
  Check,
  PanelRightClose,
  PanelRightOpen,
  X,
  FileCode,
  Tag,
} from 'lucide-react';
import { compilerApi } from '../../services/compiler_api';
import { gitopsApi } from '../../services/gitops_api';
import { scenarioApi, InventoryItem } from '../../services/scenario_api';
import {
  ActionSymbolItem,
  StepSymbolItem,
  ValidationResult,
} from '../../types/compiler';
import { VersionHistoryModal } from '../scenarios/VersionHistoryModal';

export type StudioArtifactType =
  | 'blueprint'
  | 'action'
  | 'step'
  | 'target'
  | 'launch_config';

interface ScenarioStudioProps {
  artifactType: StudioArtifactType;
}

export const ScenarioStudio: React.FC<ScenarioStudioProps> = ({ artifactType }) => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const pathParam = searchParams.get('path');
  const domainParam = searchParams.get('domain');

  // Domain states
  const [availableDomains, setAvailableDomains] = useState<string[]>([]);
  const [selectedDomain, setSelectedDomain] = useState<string>(domainParam || 'cpt');

  // Code and Editor states
  const [code, setCode] = useState<string>('');
  const [initialCode, setInitialCode] = useState<string>('');
  const [isLockedFile, setIsLockedFile] = useState<boolean>(false);
  const [filePath, setFilePath] = useState<string>('');

  // Live Suggestions & Symbols from API
  const [actionSymbols, setActionSymbols] = useState<ActionSymbolItem[]>([]);
  const [stepSymbols, setStepSymbols] = useState<StepSymbolItem[]>([]);
  const [targets, setTargets] = useState<InventoryItem[]>([]);
  const [launchConfigs, setLaunchConfigs] = useState<InventoryItem[]>([]);
  const [isLoadingSymbols, setIsLoadingSymbols] = useState<boolean>(false);

  // Suggestions panel UI
  const [isSuggestionsOpen, setIsSuggestionsOpen] = useState<boolean>(true);
  const [suggestionSearch, setSuggestionSearch] = useState<string>('');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Validation
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [validationResult, setValidationResult] = useState<ValidationResult | null>(null);

  // PR Modal
  const [isPrModalOpen, setIsPrModalOpen] = useState<boolean>(false);
  const [prTitle, setPrTitle] = useState<string>('');
  const [prDescription, setPrDescription] = useState<string>('');
  const [prAuthor, setPrAuthor] = useState<string>('Automation Engineer');
  const [isCreatingPR, setIsCreatingPR] = useState<boolean>(false);
  const [prSuccessMsg, setPrSuccessMsg] = useState<string | null>(null);
  const [prErrorMsg, setPrErrorMsg] = useState<string | null>(null);

  // Version History Modal
  const [historyOpen, setHistoryOpen] = useState<boolean>(false);

  // Monaco Refs
  const monacoRef = useRef<Monaco | null>(null);
  const editorRef = useRef<any>(null);
  const completionProviderRef = useRef<any>(null);

  // Title and configuration by artifact type
  const typeConfig = useMemo(() => {
    switch (artifactType) {
      case 'blueprint':
        return {
          title: 'Blueprint Studio',
          idPrefix: `domains/${selectedDomain}/blueprints/`,
          sampleId: 'NEW_BLUEPRINT',
          ext: '.yaml',
          validateFn: (content: string) => compilerApi.validateBlueprint(content),
          schemaType: 'Blueprint',
          docPrompt: 'Tổ hợp các Actions nghiệp vụ thành luồng thực thi tổng thể',
        };
      case 'action':
        return {
          title: 'Action Studio',
          idPrefix: `domains/${selectedDomain}/actions/`,
          sampleId: 'NEW_ACTION',
          ext: '.yaml',
          validateFn: (content: string) => compilerApi.validateAction(content),
          schemaType: 'Action',
          docPrompt: 'Tập hợp chuỗi Steps thực thi nghiệp vụ có tham số đầu vào/ra',
        };
      case 'step':
        return {
          title: 'Step Studio',
          idPrefix: `domains/${selectedDomain}/steps/`,
          sampleId: 'NEW_STEP',
          ext: '.yaml',
          validateFn: (content: string) => compilerApi.validateStep(content),
          schemaType: 'Step',
          docPrompt: 'Khối thực thi đơn lẻ (click, keypress, launch app, goto, fill)',
        };
      case 'target':
        return {
          title: 'Target Studio',
          idPrefix: `domains/${selectedDomain}/inventory/targets/`,
          sampleId: 'NEW_TARGET',
          ext: '.yaml',
          validateFn: (content: string) => compilerApi.validateTarget(content),
          schemaType: 'Target',
          docPrompt: 'Bộ nhận diện phần tử UI đa phương thức (protocol, dom, image, ocr)',
        };
      case 'launch_config':
        return {
          title: 'Launch Config Studio',
          idPrefix: `domains/${selectedDomain}/inventory/launch_configs/`,
          sampleId: 'NEW_LAUNCH_CONFIG',
          ext: '.yaml',
          validateFn: (content: string) => compilerApi.validateLaunchConfig(content),
          schemaType: 'AppLaunchConfig',
          docPrompt: 'Cấu hình tham số khởi chạy ứng dụng desktop và điều kiện sẵn sàng',
        };
    }
  }, [artifactType, selectedDomain]);

  // Target Subtype (Desktop App vs Web Browser)
  const [targetSubtype, setTargetSubtype] = useState<'app' | 'web'>('app');

  // Modern Template Generator
  const generateModernTemplate = (dom: string, tSub: 'app' | 'web' = targetSubtype): string => {
    switch (artifactType) {
      case 'blueprint':
        return `# Version: 1.0
blueprint_id: domains/${dom}/blueprints/RENAME_DEVICE_BLUEPRINT
description: "Quy trình tự động hóa cấu hình thiết bị qua ứng dụng"
classification:
  department: GENERAL
  sensitivity_level: LOW
  compliance_tags: []
options:
  max_retries: 1
  global_timeout_ms: 60000
  screenshot_level: on_fail
  record_video: always
  step_delay_ms: 500
inputs:
  - new_display_name
actions:
  init:
    - name: init_app
      action_id: domains/${dom}/actions/INIT_CPT_APP
  process:
    - name: main_process
      action_id: domains/${dom}/actions/RENAME_ROUTER3_PROCESS
      data_mapping:
        new_display_name: "{{ inputs.new_display_name }}"
  end: []
assertions: []
`;
      case 'action':
        return `action_id: domains/${dom}/actions/RENAME_ROUTER3_PROCESS
description: "Thực hiện tìm thiết bị, chuyển tab và cập nhật tham số mới"
inputs:
  - new_display_name
steps:
  - step_order: 1
    step_id: domains/${dom}/steps/STEP_SWITCH_TAB_CONFIG

  - step_order: 2
    step_id: domains/${dom}/steps/STEP_FILL_DISPLAY_NAME
    with:
      new_display_name: "{{ inputs.new_display_name }}"

  - step_order: 3
    step_id: domains/${dom}/steps/STEP_CLICK_SAVE
`;
      case 'step':
        return `step_id: domains/${dom}/steps/STEP_FILL_DISPLAY_NAME
type: app_keypress
description: "Click vào ô Display Name và gửi phím tắt để gõ tên mới"
target: domains/${dom}/inventory/targets/TARGET_INPUT_DISPLAY_NAME
scope: cpt_device_modal
keys:
  - '^a'
  - '{BACKSPACE}'
  - '{{ inputs.new_display_name }}'
delay_between_keys_ms: 100
`;
      case 'target':
        if (tSub === 'app') {
          return `target_id: domains/${dom}/inventory/targets/TARGET_INPUT_DISPLAY_NAME
name: "Ô nhập Display Name của Thiết bị"
description: "Bộ nhận diện phần tử ứng dụng Desktop (UIA)"
search_order:
  - protocol
timeout_ms: 5000
protocol:
  engine: uia
  path:
    - control_type: Edit
      automation_id: "m_displayNameEdit"
`;
        } else {
          return `target_id: domains/${dom}/inventory/targets/TARGET_SUBMIT_BUTTON
name: "Nút Đăng Nhập / Xác Nhận"
description: "Bộ nhận diện phần tử Web qua DOM"
search_order:
  - dom
  - image
  - ocr
timeout_ms: 5000
dom:
  ancestry_chain: []
  target:
    physical:
      tag_name: button
      stable_attributes:
        type: submit
    text:
      must_contain:
        - "Sign In"
`;
        }
      case 'launch_config':
        return `config_id: domains/${dom}/inventory/launch_configs/LAUNCH_CPT
command:
  - 'C:\\Program Files\\Cisco Packet Tracer 8.2.2\\bin\\PacketTracer.exe'
args:
  - 'C:\\Assignment\\MMT\\CPT\\netcon.pkt'
working_dir: 'C:\\Program Files\\Cisco Packet Tracer 8.2.2\\bin'
startup_probe:
  process_name: 'PacketTracer.exe'
  window_title_pattern: '.*Cisco Packet Tracer.*'
  timeout_seconds: 30.0
lifecycle:
  postStart:
    action: maximize
`;
    }
  };

  // Load Domains and API Symbols
  const loadSymbolsAndDomains = async () => {
    try {
      setIsLoadingSymbols(true);
      const doms = await scenarioApi.getDomains();
      setAvailableDomains(doms);
      if (!doms.includes(selectedDomain) && doms.length > 0) {
        setSelectedDomain(doms[0]);
      }

      // Fetch suggestion items based on what this studio needs
      if (artifactType === 'blueprint') {
        const acts = await compilerApi.listActionSymbols();
        setActionSymbols(acts);
      } else if (artifactType === 'action') {
        const stps = await compilerApi.listStepSymbols();
        setStepSymbols(stps);
      } else if (artifactType === 'step') {
        const [tgList, lcList] = await Promise.all([
          scenarioApi.getTargets(),
          scenarioApi.getLaunchConfigs(),
        ]);
        setTargets(tgList);
        setLaunchConfigs(lcList);
      }
    } catch (err) {
      console.error('Lỗi khi tải symbols từ API:', err);
    } finally {
      setIsLoadingSymbols(false);
    }
  };

  useEffect(() => {
    loadSymbolsAndDomains();
  }, [artifactType]);

  // Load Existing File or Modern Template
  useEffect(() => {
    if (pathParam) {
      setIsLockedFile(true);
      setFilePath(pathParam);
      scenarioApi
        .getContent(pathParam)
        .then((res) => {
          setCode(res.content);
          setInitialCode(res.content);
        })
        .catch((err) => {
          console.error('Lỗi khi đọc file kịch bản:', err);
          alert(`Không thể đọc file: ${err.message}`);
        });
    } else {
      setIsLockedFile(false);
      const initial = generateModernTemplate(selectedDomain);
      setCode(initial);
      setInitialCode(initial);
    }
  }, [pathParam, selectedDomain]);

  // Extract ID from current code
  const currentExtractedId = useMemo(() => {
    try {
      const parsed: any = yaml.load(code);
      if (parsed && typeof parsed === 'object') {
        return (
          parsed.blueprint_id ||
          parsed.action_id ||
          parsed.step_id ||
          parsed.target_id ||
          parsed.config_id ||
          ''
        );
      }
    } catch {
      // Ignored during typing
    }
    return '';
  }, [code]);

  // Setup Monaco Autocomplete connected to API symbols
  const handleEditorDidMount = (editor: any, monaco: Monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;

    // Ép buộc kết thúc dòng là LF (\n) thay vì CRLF trên Windows
    const model = editor.getModel();
    if (model) {
      model.setEOL(monaco.editor.EndOfLineSequence.LF);
    }

    // Dispose previous provider if any
    if (completionProviderRef.current) {
      completionProviderRef.current.dispose();
    }

    completionProviderRef.current = monaco.languages.registerCompletionItemProvider('yaml', {
      provideCompletionItems: (model: any, position: any) => {
        const word = model.getWordUntilPosition(position);
        const range = {
          startLineNumber: position.lineNumber,
          endLineNumber: position.lineNumber,
          startColumn: word.startColumn,
          endColumn: word.endColumn,
        };

        const suggestions: any[] = [];

        // 1. Blueprint: Suggest Actions
        if (artifactType === 'blueprint') {
          actionSymbols.forEach((act) => {
            const domain = act.action_id.split('/')[1] || '';
            suggestions.push({
              label: act.action_id,
              kind: monaco.languages.CompletionItemKind.Reference,
              insertText: act.action_id,
              detail: `[Action] ${act.action_id.split('/').pop()} (${domain})`,
              documentation: `Description: ${act.description || 'None'}\nInputs: ${act.inputs.join(', ') || 'none'}\nOutputs: ${act.outputs.join(', ') || 'none'}`,
              range,
            });
          });
        }

        // 2. Action: Suggest Steps
        if (artifactType === 'action') {
          stepSymbols.forEach((st) => {
            suggestions.push({
              label: st.step_id,
              kind: monaco.languages.CompletionItemKind.Reference,
              insertText: st.step_id,
              detail: `[Step: ${st.type}] ${st.step_id}`,
              documentation: `Description: ${st.description || 'None'}\nRequired: ${(st.required_vars || []).join(', ') || 'none'}`,
              range,
            });
          });
        }

        // 3. Step: Suggest Targets and Launch Configs
        if (artifactType === 'step') {
          targets.forEach((tg) => {
            suggestions.push({
              label: tg.item_id,
              kind: monaco.languages.CompletionItemKind.Reference,
              insertText: tg.item_id,
              detail: `[Target] ${tg.name || tg.item_id}`,
              documentation: `Selector: ${tg.summary || 'None'}\nDomain: ${tg.domain}`,
              range,
            });
          });

          launchConfigs.forEach((lc) => {
            suggestions.push({
              label: lc.item_id,
              kind: monaco.languages.CompletionItemKind.Reference,
              insertText: lc.item_id,
              detail: `[Launch Config] ${lc.item_id}`,
              documentation: `App Path: ${lc.summary || 'None'}`,
              range,
            });
          });
        }

        return { suggestions };
      },
    });
  };

  // Insert snippet from Suggestions Panel into Editor
  const handleInsertSnippet = (snippet: string) => {
    if (!editorRef.current) return;
    const editor = editorRef.current;
    const position = editor.getPosition();
    editor.executeEdits('suggestion-insert', [
      {
        range: {
          startLineNumber: position.lineNumber,
          startColumn: position.column,
          endLineNumber: position.lineNumber,
          endColumn: position.column,
        },
        text: snippet,
      },
    ]);
    editor.focus();
  };

  const handleCopyText = (text: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(text);
    setCopiedId(text);
    setTimeout(() => setCopiedId(null), 2000);
  };

  // Validate Code
  const handleValidate = async () => {
    try {
      setIsValidating(true);
      setValidationResult(null);
      const res = await typeConfig.validateFn(code);
      setValidationResult(res);
    } catch (err: any) {
      setValidationResult({
        is_valid: false,
        schema_type: typeConfig.schemaType,
        message: err.message || 'Lỗi kiểm tra cú pháp kịch bản',
        errors: [err.message],
        warnings: [],
      });
    } finally {
      setIsValidating(false);
    }
  };

  // Open PR Modal
  const handleOpenPrModal = () => {
    const isNew = !isLockedFile;
    const inferredId = currentExtractedId.split('/').pop() || typeConfig.sampleId;
    setPrTitle(isNew ? `Add ${artifactType} ${inferredId}` : `Update ${artifactType} ${inferredId}`);
    setPrDescription(`Tạo/cập nhật ${typeConfig.title} qua GitOps`);
    setPrSuccessMsg(null);
    setPrErrorMsg(null);
    setIsPrModalOpen(true);
  };

  // Save PR
  const handleSavePR = async () => {
    if (!prTitle.trim()) {
      alert('Vui lòng nhập tiêu đề Pull Request');
      return;
    }

    try {
      setIsCreatingPR(true);
      setPrErrorMsg(null);
      setPrSuccessMsg(null);

      const targetPath = isLockedFile
        ? filePath
        : currentExtractedId
        ? `${currentExtractedId}${typeConfig.ext}`
        : `${typeConfig.idPrefix}${typeConfig.sampleId}${typeConfig.ext}`;

      const res = await gitopsApi.createPR({
        title: prTitle.trim(),
        description: prDescription.trim(),
        author: prAuthor.trim() || 'Automation Engineer',
        files: [
          {
            extension: '.yaml',
            content: code.replace(/\r\n/g, '\n').replace(/\r/g, '\n'),
            change_type: isLockedFile ? 'modify' : 'add',
          },
        ],
      });

      setPrSuccessMsg(`Đã tạo PR #${res.id} thành công! Đang chuyển hướng sang trang review...`);
      setTimeout(() => {
        setIsPrModalOpen(false);
        navigate(`/gitops/prs/${res.id}`);
      }, 1500);
    } catch (err: any) {
      setPrErrorMsg(err.response?.data?.detail || err.message || 'Lỗi khi tạo Pull Request');
    } finally {
      setIsCreatingPR(false);
    }
  };

  const hasChanges = isLockedFile ? code.trim() !== initialCode.trim() : code.trim().length > 0;

  // Filtered symbols for right panel
  const filteredActionSymbols = useMemo(() => {
    const q = suggestionSearch.toLowerCase();
    return actionSymbols.filter(
      (a) =>
        a.action_id.toLowerCase().includes(q) ||
        (a.description && a.description.toLowerCase().includes(q))
    );
  }, [actionSymbols, suggestionSearch]);

  const filteredStepSymbols = useMemo(() => {
    const q = suggestionSearch.toLowerCase();
    return stepSymbols.filter(
      (s) =>
        s.step_id.toLowerCase().includes(q) ||
        (s.description && s.description.toLowerCase().includes(q)) ||
        s.type.toLowerCase().includes(q)
    );
  }, [stepSymbols, suggestionSearch]);

  const filteredTargets = useMemo(() => {
    const q = suggestionSearch.toLowerCase();
    return targets.filter(
      (t) =>
        t.item_id.toLowerCase().includes(q) ||
        (t.name && t.name.toLowerCase().includes(q)) ||
        (t.summary && t.summary.toLowerCase().includes(q))
    );
  }, [targets, suggestionSearch]);

  const filteredLaunchConfigs = useMemo(() => {
    const q = suggestionSearch.toLowerCase();
    return launchConfigs.filter(
      (lc) =>
        lc.item_id.toLowerCase().includes(q) ||
        (lc.name && lc.name.toLowerCase().includes(q)) ||
        (lc.summary && lc.summary.toLowerCase().includes(q))
    );
  }, [launchConfigs, suggestionSearch]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Top Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate(-1)}
            style={{ padding: '8px 12px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '6px' }}
            title="Quay lại trang trước"
          >
            <ArrowLeft size={16} />
            <span>Quay lại</span>
          </button>

          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <h1 style={{ fontSize: '1.75rem', margin: 0 }}>{typeConfig.title}</h1>
              {isLockedFile ? (
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontWeight: 700,
                    padding: '2px 8px',
                    borderRadius: '12px',
                    background: 'rgba(56, 189, 248, 0.15)',
                    color: '#38bdf8',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
                  }}
                >
                  Đang sửa: {filePath}
                </span>
              ) : (
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontWeight: 700,
                    padding: '2px 8px',
                    borderRadius: '12px',
                    background: 'rgba(99, 102, 241, 0.15)',
                    color: '#a5b4fc',
                    border: '1px solid rgba(99, 102, 241, 0.3)',
                  }}
                >
                  Tạo kịch bản mới
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Action Controls */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'nowrap' }}>
          {/* Domain selector if creating new */}
          {!isLockedFile && availableDomains.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Phân vùng:</span>
              <select
                className="input-control"
                value={selectedDomain}
                onChange={(e) => {
                  setSelectedDomain(e.target.value);
                  const updated = generateModernTemplate(e.target.value);
                  setCode(updated);
                  setInitialCode(updated);
                }}
                style={{ height: '36px', fontSize: '0.82rem', minWidth: '130px' }}
              >
                {availableDomains.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Target Subtype selector if creating new target */}
          {!isLockedFile && artifactType === 'target' && (
            <div style={{ display: 'flex', alignItems: 'center', background: 'rgba(255,255,255,0.05)', borderRadius: '6px', padding: '3px', border: '1px solid var(--border-subtle)' }}>
              <button
                type="button"
                onClick={() => {
                  setTargetSubtype('app');
                  const updated = generateModernTemplate(selectedDomain, 'app');
                  setCode(updated);
                  setInitialCode(updated);
                }}
                style={{
                  padding: '4px 10px',
                  fontSize: '0.75rem',
                  border: 'none',
                  borderRadius: '4px',
                  background: targetSubtype === 'app' ? 'var(--accent-primary)' : 'transparent',
                  color: targetSubtype === 'app' ? '#ffffff' : 'var(--text-muted)',
                  cursor: 'pointer',
                  fontWeight: targetSubtype === 'app' ? 600 : 400,
                  transition: 'all 0.15s ease',
                }}
              >
                Desktop App (UIA)
              </button>
              <button
                type="button"
                onClick={() => {
                  setTargetSubtype('web');
                  const updated = generateModernTemplate(selectedDomain, 'web');
                  setCode(updated);
                  setInitialCode(updated);
                }}
                style={{
                  padding: '4px 10px',
                  fontSize: '0.75rem',
                  border: 'none',
                  borderRadius: '4px',
                  background: targetSubtype === 'web' ? 'var(--accent-primary)' : 'transparent',
                  color: targetSubtype === 'web' ? '#ffffff' : 'var(--text-muted)',
                  cursor: 'pointer',
                  fontWeight: targetSubtype === 'web' ? 600 : 400,
                  transition: 'all 0.15s ease',
                }}
              >
                Web Browser (DOM)
              </button>
            </div>
          )}

          {/* Version History Button if file exists */}
          {isLockedFile && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setHistoryOpen(true)}
              style={{ padding: '8px 14px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '6px' }}
            >
              <History size={15} />
              <span>Lịch Sử</span>
            </button>
          )}

          {/* Syntax Validation Button */}
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleValidate}
            disabled={isValidating}
            style={{ padding: '8px 14px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '6px' }}
          >
            <Code2 size={15} />
            <span>{isValidating ? 'Đang kiểm tra...' : 'Kiểm Tra Cú Pháp'}</span>
          </button>

          {/* Toggle Suggestions Panel */}
          <button
            type="button"
            className={`btn ${isSuggestionsOpen ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setIsSuggestionsOpen(!isSuggestionsOpen)}
            style={{ padding: '8px 12px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '6px' }}
            title={isSuggestionsOpen ? 'Thu gọn panel gợi ý' : 'Mở thư viện gợi ý & symbols'}
          >
            <Sparkles size={15} />
            <span>Gợi Ý ({artifactType === 'blueprint' ? actionSymbols.length : artifactType === 'action' ? stepSymbols.length : targets.length + launchConfigs.length})</span>
          </button>

          {/* Save / Create PR */}
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleOpenPrModal}
            disabled={!hasChanges}
            style={{ padding: '8px 18px', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '6px' }}
          >
            <GitPullRequest size={16} />
            <span>{isLockedFile ? 'Mở PR Cập Nhật' : 'Tạo Kịch Bản (PR)'}</span>
          </button>
        </div>
      </div>

      {/* Validation Result Banner */}
      {validationResult && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: 'var(--radius-md)',
            background: validationResult.is_valid ? 'rgba(16, 185, 129, 0.12)' : 'rgba(244, 63, 94, 0.12)',
            border: `1px solid ${validationResult.is_valid ? 'rgba(16, 185, 129, 0.35)' : 'rgba(244, 63, 94, 0.35)'}`,
            color: validationResult.is_valid ? '#34d399' : '#fb7185',
            fontSize: '0.85rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600 }}>
            {validationResult.is_valid ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
            <span>{validationResult.message}</span>
          </div>
          {validationResult.errors && validationResult.errors.length > 0 && (
            <ul style={{ margin: '4px 0 0 20px', padding: 0, fontSize: '0.8rem' }}>
              {validationResult.errors.map((e, idx) => (
                <li key={idx}>{e}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Main Studio Body: Editor + Suggestions Drawer */}
      <div style={{ display: 'grid', gridTemplateColumns: isSuggestionsOpen ? '1fr 340px' : '1fr', gap: '16px', height: 'calc(100vh - 220px)' }}>
        {/* Editor Box */}
        <div
          className="glass-panel"
          style={{
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
            padding: 0,
            borderRadius: 'var(--radius-md)',
          }}
        >
          <div
            style={{
              padding: '10px 16px',
              borderBottom: '1px solid var(--border-subtle)',
              background: 'rgba(255, 255, 255, 0.02)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              fontSize: '0.78rem',
              color: 'var(--text-muted)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <FileCode size={14} color="var(--accent-cyan)" />
              <span style={{ fontFamily: 'var(--font-mono)' }}>
                {isLockedFile ? filePath : `${typeConfig.idPrefix}${currentExtractedId.split('/').pop() || typeConfig.sampleId}${typeConfig.ext}`}
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span>YAML Mode</span>
              {hasChanges && <span style={{ color: '#fbbf24', fontWeight: 600 }}>● Đã thay đổi</span>}
            </div>
          </div>

          <div style={{ flex: 1, minHeight: 0 }}>
            <Editor
              height="100%"
              defaultLanguage="yaml"
              theme="vs-dark"
              value={code}
              onChange={(val) => setCode(val || '')}
              onMount={handleEditorDidMount}
              options={{
                fontSize: 13,
                lineNumbers: 'on',
                minimap: { enabled: true },
                automaticLayout: true,
                scrollBeyondLastLine: false,
                tabSize: 2,
                suggestOnTriggerCharacters: true,
                quickSuggestions: { other: true, comments: false, strings: true },
              }}
            />
          </div>
        </div>

        {/* Right Suggestions / Symbol Library Panel */}
        {isSuggestionsOpen && (
          <div
            className="glass-panel"
            style={{
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
              padding: 0,
              borderRadius: 'var(--radius-md)',
            }}
          >
            {/* Header */}
            <div
              style={{
                padding: '12px 16px',
                borderBottom: '1px solid var(--border-subtle)',
                background: 'rgba(255, 255, 255, 0.02)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Sparkles size={15} color="#38bdf8" />
                <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  Gợi Ý & Thư Viện Symbols
                </span>
              </div>
              <button
                type="button"
                onClick={loadSymbolsAndDomains}
                title="Tải lại symbols từ API"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <RefreshCw size={13} className={isLoadingSymbols ? 'animate-spin' : ''} />
              </button>
            </div>

            {/* Search within suggestions */}
            <div style={{ padding: '10px 14px', borderBottom: '1px solid var(--border-subtle)' }}>
              <div style={{ position: 'relative' }}>
                <Search
                  size={14}
                  style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }}
                />
                <input
                  type="text"
                  className="input-control"
                  placeholder="Lọc symbols..."
                  value={suggestionSearch}
                  onChange={(e) => setSuggestionSearch(e.target.value)}
                  style={{ paddingLeft: '30px', height: '32px', fontSize: '0.8rem' }}
                />
              </div>
            </div>

            {/* Suggestion Items List */}
            <div style={{ flex: 1, overflowY: 'auto', padding: '12px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {/* Blueprint -> Show Actions */}
              {artifactType === 'blueprint' && (
                <>
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                    Available Actions ({filteredActionSymbols.length})
                  </div>
                  {filteredActionSymbols.length === 0 ? (
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', textAlign: 'center', padding: '20px' }}>
                      Không tìm thấy Action nào.
                    </div>
                  ) : (
                    filteredActionSymbols.map((act) => (
                      <div
                        key={act.action_id}
                        style={{
                          padding: '10px',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(255, 255, 255, 0.02)',
                          border: '1px solid var(--border-subtle)',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '6px',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                          <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>
                            {act.action_id.split('/').pop()}
                          </span>
                          <span style={{ fontSize: '0.68rem', padding: '1px 6px', borderRadius: '4px', background: 'rgba(99, 102, 241, 0.12)', color: '#a5b4fc' }}>
                            {act.action_id.split('/')[1] || 'action'}
                          </span>
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {act.description || act.action_id}
                        </div>
                        {act.inputs.length > 0 && (
                          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                            <strong>Inputs:</strong> {act.inputs.join(', ')}
                          </div>
                        )}
                        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '6px', marginTop: '4px' }}>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => handleCopyText(act.action_id, e)}
                            style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                            title="Sao chép action_id"
                          >
                            {copiedId === act.action_id ? <Check size={11} /> : <Copy size={11} />}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() =>
                              handleInsertSnippet(
                                `    - name: ${act.action_id.split('/').pop()?.toLowerCase() || 'exec_action'}\n      action_id: ${act.action_id}\n      data_mapping:\n` +
                                  act.inputs.map((inp: string) => `        ${inp}: "{{ inputs.${inp} }}"`).join('\n') +
                                  '\n'
                              )
                            }
                            style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                          >
                            + Chèn
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </>
              )}

              {/* Action -> Show Steps */}
              {artifactType === 'action' && (
                <>
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                    Available Steps ({filteredStepSymbols.length})
                  </div>
                  {filteredStepSymbols.length === 0 ? (
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', textAlign: 'center', padding: '20px' }}>
                      Không tìm thấy Step nào.
                    </div>
                  ) : (
                    filteredStepSymbols.map((st) => (
                      <div
                        key={st.step_id}
                        style={{
                          padding: '10px',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(255, 255, 255, 0.02)',
                          border: '1px solid var(--border-subtle)',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '6px',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                          <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>
                            {st.step_id.split('/').pop()}
                          </span>
                          <span style={{ fontSize: '0.68rem', padding: '1px 6px', borderRadius: '4px', background: 'rgba(14, 165, 233, 0.12)', color: '#7dd3fc' }}>
                            {st.type}
                          </span>
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {st.description || st.step_id}
                        </div>
                        {st.required_vars && st.required_vars.length > 0 && (
                          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                            <strong>Required:</strong> {st.required_vars.join(', ')}
                          </div>
                        )}
                        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '6px', marginTop: '4px' }}>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={(e) => handleCopyText(st.step_id, e)}
                            style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                            title="Sao chép step_id"
                          >
                            {copiedId === st.step_id ? <Check size={11} /> : <Copy size={11} />}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() =>
                              handleInsertSnippet(
                                `  - step_order: 1\n    step_id: ${st.step_id}\n` +
                                  (st.required_vars && st.required_vars.length > 0
                                    ? `    with:\n` + st.required_vars.map((v: string) => `      ${v}: "{{ inputs.${v} }}"`).join('\n') + '\n'
                                    : '')
                              )
                            }
                            style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                          >
                            + Chèn
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </>
              )}

              {/* Step -> Show Targets & Launch Configs */}
              {artifactType === 'step' && (
                <>
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                    Available Targets ({filteredTargets.length})
                  </div>
                  {filteredTargets.map((tg) => (
                    <div
                      key={tg.item_id}
                      style={{
                        padding: '10px',
                        borderRadius: 'var(--radius-sm)',
                        background: 'rgba(255, 255, 255, 0.02)',
                        border: '1px solid var(--border-subtle)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '4px',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                        <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>
                          {tg.item_id.split('/').pop()}
                        </span>
                        <span style={{ fontSize: '0.68rem', padding: '1px 6px', borderRadius: '4px', background: 'rgba(6, 182, 212, 0.12)', color: '#38bdf8' }}>
                          Target
                        </span>
                      </div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>{tg.name}</div>
                      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '6px', marginTop: '4px' }}>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={(e) => handleCopyText(tg.item_id, e)}
                          style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                          title="Sao chép target_id"
                        >
                          {copiedId === tg.item_id ? <Check size={11} /> : <Copy size={11} />}
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => handleInsertSnippet(`target: ${tg.item_id}\n`)}
                          style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                        >
                          + Chèn Target
                        </button>
                      </div>
                    </div>
                  ))}

                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginTop: '10px' }}>
                    Available Launch Configs ({filteredLaunchConfigs.length})
                  </div>
                  {filteredLaunchConfigs.map((lc) => (
                    <div
                      key={lc.item_id}
                      style={{
                        padding: '10px',
                        borderRadius: 'var(--radius-sm)',
                        background: 'rgba(255, 255, 255, 0.02)',
                        border: '1px solid var(--border-subtle)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '4px',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                        <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#c084fc', fontFamily: 'var(--font-mono)' }}>
                          {lc.item_id.split('/').pop()}
                        </span>
                        <span style={{ fontSize: '0.68rem', padding: '1px 6px', borderRadius: '4px', background: 'rgba(168, 85, 247, 0.12)', color: '#c084fc' }}>
                          LaunchConfig
                        </span>
                      </div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>{lc.summary}</div>
                      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '6px', marginTop: '4px' }}>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={(e) => handleCopyText(lc.item_id, e)}
                          style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                          title="Sao chép config_id"
                        >
                          {copiedId === lc.item_id ? <Check size={11} /> : <Copy size={11} />}
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => handleInsertSnippet(`launch_config: ${lc.item_id}\n`)}
                          style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                        >
                          + Chèn Config
                        </button>
                      </div>
                    </div>
                  ))}
                </>
              )}

              {/* Target -> Selector Snippets */}
              {artifactType === 'target' && (
                <>
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                    Khối Nhận Diện Mẫu (Snippets)
                  </div>

                  {/* UIA Protocol */}
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-subtle)', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#a5b4fc' }}>UIA Protocol (Desktop)</span>
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Cấu hình tìm kiếm control Windows qua UI Automation</div>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleInsertSnippet(`protocol:\n  engine: uia\n  path:\n    - control_type: Button\n      name: "Submit"\n`)}
                      style={{ padding: '4px 8px', fontSize: '0.72rem', alignSelf: 'flex-end', marginTop: '4px' }}
                    >
                      + Chèn UIA
                    </button>
                  </div>

                  {/* DOM Strategy */}
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-subtle)', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#38bdf8' }}>DOM Strategy (Web)</span>
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Cấu hình định vị phần tử Web HTML / Text</div>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleInsertSnippet(`dom:\n  ancestry_chain: []\n  target:\n    physical:\n      tag_name: button\n      stable_attributes:\n        type: submit\n    text:\n      must_contain:\n        - "Sign In"\n`)}
                      style={{ padding: '4px 8px', fontSize: '0.72rem', alignSelf: 'flex-end', marginTop: '4px' }}
                    >
                      + Chèn DOM
                    </button>
                  </div>

                  {/* Image Match */}
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-subtle)', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#f59e0b' }}>OpenCV Image (Visual)</span>
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Tìm kiếm phần tử trên màn hình bằng ảnh mẫu template</div>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleInsertSnippet(`image:\n  template_path: "domains/${selectedDomain}/inventory/images/sample.png"\n  threshold: 0.85\n`)}
                      style={{ padding: '4px 8px', fontSize: '0.72rem', alignSelf: 'flex-end', marginTop: '4px' }}
                    >
                      + Chèn Image
                    </button>
                  </div>

                  {/* OCR Match */}
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-subtle)', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#34d399' }}>OCR Match (Visual)</span>
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Tìm kiếm phần tử qua nhận diện chữ trên màn hình</div>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleInsertSnippet(`ocr:\n  text: "Save Changes"\n  lang: "eng"\n`)}
                      style={{ padding: '4px 8px', fontSize: '0.72rem', alignSelf: 'flex-end', marginTop: '4px' }}
                    >
                      + Chèn OCR
                    </button>
                  </div>
                </>
              )}

              {/* Launch Config -> Schema Tips */}
              {artifactType === 'launch_config' && (
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(99, 102, 241, 0.08)', border: '1px solid rgba(99, 102, 241, 0.2)' }}>
                    <strong>Cú pháp chuẩn GitOps:</strong>
                    <p style={{ margin: '6px 0 0 0', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      Mọi kịch bản sẽ được xác thực qua Pydantic backend model khi bạn nhấn "Kiểm Tra Cú Pháp".
                    </p>
                  </div>
                  <div style={{ padding: '10px', borderRadius: 'var(--radius-sm)', background: 'rgba(56, 189, 248, 0.08)', border: '1px solid rgba(56, 189, 248, 0.2)' }}>
                    <strong>Quy trình GitOps PR:</strong>
                    <p style={{ margin: '6px 0 0 0', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      Sau khi lưu thành công, hệ thống tự động mở Pull Request để review code và gộp vào nhánh chính (main).
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Version History Modal */}
      {historyOpen && isLockedFile && (
        <VersionHistoryModal
          isOpen={true}
          filePath={filePath}
          scenarioId={currentExtractedId}
          onClose={() => setHistoryOpen(false)}
        />
      )}

      {/* PR Creation Modal */}
      {isPrModalOpen && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(7, 10, 18, 0.8)',
            backdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '24px',
          }}
        >
          <div
            className="glass-panel"
            style={{
              width: '100%',
              maxWidth: '560px',
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
              padding: '24px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <GitPullRequest size={20} color="var(--accent-indigo)" />
                <h3 style={{ margin: 0, fontSize: '1.1rem', color: 'var(--text-primary)' }}>
                  {isLockedFile ? 'Cập Nhật Kịch Bản (Tạo PR)' : 'Tạo Kịch Bản Mới (Tạo PR)'}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setIsPrModalOpen(false)}
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
              >
                <X size={18} />
              </button>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Tiêu Đề Pull Request *
              </label>
              <input
                type="text"
                className="input-control"
                value={prTitle}
                onChange={(e) => setPrTitle(e.target.value)}
                style={{ height: '38px', fontSize: '0.875rem' }}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Mô Tả Thay Đổi
              </label>
              <textarea
                className="input-control"
                value={prDescription}
                onChange={(e) => setPrDescription(e.target.value)}
                rows={3}
                style={{ fontSize: '0.85rem', resize: 'vertical' }}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '6px' }}>
                Tác Giả (Author) *
              </label>
              <input
                type="text"
                className="input-control"
                value={prAuthor}
                onChange={(e) => setPrAuthor(e.target.value)}
                style={{ height: '38px', fontSize: '0.875rem' }}
              />
            </div>

            {prSuccessMsg && (
              <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: 'rgba(16, 185, 129, 0.12)', color: '#34d399', fontSize: '0.82rem' }}>
                {prSuccessMsg}
              </div>
            )}

            {prErrorMsg && (
              <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: 'rgba(244, 63, 94, 0.12)', color: '#fb7185', fontSize: '0.82rem' }}>
                {prErrorMsg}
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '8px' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setIsPrModalOpen(false)}
                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
              >
                Đóng
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleSavePR}
                disabled={isCreatingPR}
                style={{ padding: '8px 18px', fontSize: '0.85rem' }}
              >
                {isCreatingPR ? 'Đang tạo PR...' : 'Tạo Pull Request'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
