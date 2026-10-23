import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Editor, { Monaco } from '@monaco-editor/react';
import * as yaml from 'js-yaml';
import {
  CheckCircle2,
  AlertTriangle,
  GitPullRequest,
  FileCode,
  ArrowRight,
  GitBranch,
  Layers,
  Code2,
  FileText,
  BookOpen,
  FolderGit2,
  RefreshCw,
  Database,
  Sparkles,
  Columns,
  Monitor,
  Lock,
  Tag,
  ArrowLeft,
  Settings2,
  Shield,
  Activity,
  ChevronDown,
  ChevronUp,
  RotateCcw,
} from 'lucide-react';
import { compilerApi } from '../../services/compiler_api';
import { gitopsApi } from '../../services/gitops_api';
import { scenarioApi } from '../../services/scenario_api';
import {
  ActionSymbolItem,
  StepSymbolItem,
  ValidationResult,
} from '../../types/compiler';
import { PullRequest } from '../../types/gitops';
import { YamlVisualizer } from '../../components/YamlVisualizer';

type ArtifactMode = 'step' | 'action' | 'blueprint';

interface DynamicFieldDoc {
  name: string;
  type: string;
  req: boolean;
  desc: string;
  enumValues?: string[];
}

export interface BlueprintMetadataState {
  description: string;
  department: string;
  sensitivity_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  compliance_tags_str: string;
  max_retries: number;
  global_timeout_ms: number;
  screenshot_level: 'on_fail' | 'none' | 'on_action_end';
  fallback_blueprint_id: string;
  // Browser Config
  record_trace: 'retain-on-failure' | 'always' | 'none';
  headless: boolean;
  viewport_width: number;
  viewport_height: number;
  timezone_id: string;
  user_agent: string;
}

const defaultBpMetadata: BlueprintMetadataState = {
  description: 'Quy trình tổng thể',
  department: 'GENERAL',
  sensitivity_level: 'LOW',
  compliance_tags_str: '',
  max_retries: 1,
  global_timeout_ms: 60000,
  screenshot_level: 'on_fail',
  fallback_blueprint_id: '',
  record_trace: 'retain-on-failure',
  headless: true,
  viewport_width: 1920,
  viewport_height: 1080,
  timezone_id: 'Asia/Ho_Chi_Minh',
  user_agent: '',
};

const defaultAction = `action_id: domains/pizza/actions/FILL_FORM
description: "Thực hiện điền form"
inputs:
  - target_url
  - customer_name
  - phone
  - email
  - customer_label
  - phone_label
  - email_label
outputs:
  - text_banner
steps:
  - step_order: 1
    step_id: _system/steps/STEP_GOTO
    with:
      target_url: "{{ inputs.target_url }}"

  - step_order: 2
    step_id: domains/pizza/steps/STEP_FILL_INPUT
    with:
      label: "{{ inputs.customer_label }}"
      input_val: "{{ inputs.customer_name }}"
  
  - step_order: 3
    step_id: domains/pizza/steps/STEP_FILL_INPUT
    with:
      label: "{{ inputs.phone_label }}"
      input_val: "{{ inputs.phone }}"

  - step_order: 4
    step_id: domains/pizza/steps/STEP_FILL_INPUT
    with:
      label: "{{ inputs.email_label }}"
      input_val: "{{ inputs.email }}"
  
  - step_order: 5
    step_id: domains/pizza/steps/STEP_CLICK_BUTTON
    is_commit: true
  
  - step_order: 6
    step_id: domains/pizza/steps/STEP_EXTRACT_BANNER
    assign_to: text_banner

mock_outputs:
  text_banner: "🎉 Order submitted successfully!"

assertions:
  - that:
      - "text_banner == '🎉 Order submitted successfully!'"
    fail_msg: "Không tìm thấy banner xác nhận đặt hàng thành công!"`;

const defaultBlueprint = `blueprint_id: domains/pizza/blueprints/RUN_PROCESS
description: "Quy trình tổng thể"
classification:
  department: "GENERAL"
  sensitivity_level: "LOW"
options:
  max_retries: 1
inputs: 
  - target_url
  - customer_label
  - customer_name
  - phone
  - phone_label
  - email
  - email_label
actions:
  process:
    - name: "main_process"
      action_id: domains/pizza/actions/FILL_FORM
      data_mapping: 
        target_url: "{{ inputs.target_url}}"
        customer_label: "{{ inputs.customer_label }}"
        customer_name: "{{ inputs.customer_name }}"
        phone: "{{ inputs.phone }}"
        phone_label: "{{ inputs.phone_label }}"
        email: "{{ inputs.email }}"
        email_label: "{{ inputs.email_label }}"
assertions:
  - that:  
      - outputs.main_process.text_banner == '🎉 Order submitted successfully!'
    fail_msg: "Không tìm thấy thông báo đặt hàng thành công!"`;

const defaultStep = `{
  "type": "fill",
  "step_id": "domains/pizza/steps/STEP_FILL_INPUT",
  "locator_strategy": {
    "target": {
      "semantic": {
        "role": "textbox",
        "name": "{{ label }}"
      }
    }
  },
  "fill_value": "{{ input_val }}"
}`;

// Module-level persistent in-memory cache (Survives page navigation, prevents duplicate fetches)
const stepSymbolsCache = new Map<string, StepSymbolItem>();
const actionSymbolsCache = new Map<string, ActionSymbolItem>();
const schemaCache = new Map<string, any>();
let globalMonacoYamlProvider: { dispose: () => void } | null = null;

export interface ActionBlueprintStudioProps {
  fixedMode?: 'action' | 'blueprint';
}

export const ActionBlueprintStudio: React.FC<ActionBlueprintStudioProps> = ({ fixedMode }) => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const pathParam = searchParams.get('path');
  const modeParam = (searchParams.get('mode') as ArtifactMode | null) || fixedMode;

  const initialMode: ArtifactMode = fixedMode || (pathParam
    ? (pathParam.includes('/blueprints/') ? 'blueprint' : 'action')
    : (modeParam === 'blueprint' ? 'blueprint' : 'action'));

  const [mode, setMode] = useState<ArtifactMode>(initialMode);
  const [viewMode, setViewMode] = useState<'code' | 'split' | 'flow'>('split');
  const [code, setCode] = useState<string>(initialMode === 'blueprint' ? defaultBlueprint : defaultAction);
  const [initialCode, setInitialCode] = useState<string>('');
  const [extractedId, setExtractedId] = useState<string>('');
  const [filePath, setFilePath] = useState<string>('');
  const [isLockedFile, setIsLockedFile] = useState<boolean>(false);
  const [versionInput, setVersionInput] = useState<string>('1.0.0');
  const [isBpFormExpanded, setIsBpFormExpanded] = useState<boolean>(true);
  const [bpMetadata, setBpMetadata] = useState<BlueprintMetadataState>(defaultBpMetadata);
  const [existingBlueprints, setExistingBlueprints] = useState<string[]>([]);
  const [prTitle, setPrTitle] = useState<string>('');
  const [customBranchName, setCustomBranchName] = useState<string>('');
  const [prDescription, setPrDescription] = useState<string>('Tạo từ Artifact Studio với cache hit');
  const [authorName, setAuthorName] = useState<string>('Developer');
  const [authorRole, setAuthorRole] = useState<string>('developer');

  // Backend Schemas & Live Symbols State
  const [schemaDocs, setSchemaDocs] = useState<DynamicFieldDoc[]>([]);
  const [rawSchema, setRawSchema] = useState<any>(null);
  const [stepSymbols, setStepSymbols] = useState<StepSymbolItem[]>([]);
  const [actionSymbols, setActionSymbols] = useState<ActionSymbolItem[]>([]);
  const [isLoadingBackend, setIsLoadingBackend] = useState<boolean>(false);
  const [isCacheHit, setIsCacheHit] = useState<boolean>(false);

  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [validationResult, setValidationResult] = useState<ValidationResult | null>(null);

  const [isCreatingPR, setIsCreatingPR] = useState<boolean>(false);
  const [createdPR, setCreatedPR] = useState<PullRequest | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const monacoRef = useRef<Monaco | null>(null);
  const editorRef = useRef<any>(null);
  const isLockedFileRef = useRef<boolean>(false);
  const originalLockedIdRef = useRef<string>('');
  const syncTimeoutRef = useRef<any>(null);
  const expectedIdRef = useRef<string>('');
  const decorationsRef = useRef<string[]>([]);
  const activeModeRef = useRef<ArtifactMode>('step');
  const activeSchemaRef = useRef<any>(null);
  const stepSymbolsRef = useRef<StepSymbolItem[]>([]);
  const actionSymbolsRef = useRef<ActionSymbolItem[]>([]);

  // Keep refs in sync
  useEffect(() => {
    activeModeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    stepSymbolsRef.current = stepSymbols;
  }, [stepSymbols]);

  useEffect(() => {
    actionSymbolsRef.current = actionSymbols;
  }, [actionSymbols]);

  useEffect(() => {
    isLockedFileRef.current = isLockedFile;
    updateLockedDecorations();
  }, [isLockedFile]);

  useEffect(() => {
    expectedIdRef.current = extractedId;
    updateLockedDecorations();
  }, [extractedId]);

  // Helper to identify the single locked ID line strictly at root level
  const getRootLockedLine = (model: any, activeMode: ArtifactMode): number | null => {
    const targetKey = activeMode === 'blueprint' ? 'blueprint_id:' : activeMode === 'action' ? 'action_id:' : 'step_id:';
    const lineCount = model.getLineCount();
    for (let i = 1; i <= Math.min(20, lineCount); i++) {
      const rawLine = model.getLineContent(i);
      // Strictly root level: no leading indentation
      if (!rawLine.startsWith(' ') && !rawLine.startsWith('\t') && rawLine.trim().startsWith(targetKey)) {
        return i;
      }
    }
    return null;
  };

  // Update visual locked decorations on Monaco editor
  const updateLockedDecorations = () => {
    if (!editorRef.current || !monacoRef.current) return;
    const model = editorRef.current.getModel();
    if (!model) return;

    if (!isLockedFileRef.current) {
      decorationsRef.current = editorRef.current.deltaDecorations(decorationsRef.current, []);
      return;
    }

    const lockedLine = getRootLockedLine(model, activeModeRef.current);
    const newDecorations: any[] = [];
    if (lockedLine !== null) {
      newDecorations.push({
        range: new monacoRef.current.Range(lockedLine, 1, lockedLine, model.getLineMaxColumn(lockedLine)),
        options: {
          isWholeLine: true,
          className: 'monaco-locked-line-highlight',
          hoverMessage: {
            value: '🔒 **ID Kịch Bản Được Khóa Cố Định**: Không thể sửa đổi để bảo vệ các kịch bản đang phụ thuộc.',
          },
        },
      });
    }
    decorationsRef.current = editorRef.current.deltaDecorations(decorationsRef.current, newDecorations);
  };

  // Helper to extract # Version: ... from top of YAML
  const extractVersionFromYaml = (content: string): string => {
    const match = content.match(/^#\s*[Vv]ersion\s*:\s*([^\r\n]+)/m);
    return match ? match[1].trim() : '1.0.0';
  };

  // Helper to ensure line 1 has # Version: <version> WITHOUT modifying the rest of code or scenario ID
  const applyVersionHeaderToYaml = (
    rawCode: string,
    version: string
  ): string => {
    let lines = rawCode.split(/\r?\n/);
    // Remove existing top version comments
    while (lines.length > 0 && lines[0].trim().match(/^#\s*[Vv]ersion\s*:/)) {
      lines.shift();
    }
    const cleanVer = version.trim() || '1.0.0';
    const versionLine = `# Version: ${cleanVer}`;
    return [versionLine, ...lines].join('\n');
  };

  // Handle human version input change
  const handleVersionChange = (newVer: string) => {
    setVersionInput(newVer);
    setCode((prev) => applyVersionHeaderToYaml(prev, newVer));
  };

  // Load existing file if ?path= param is provided
  useEffect(() => {
    if (pathParam) {
      setIsLockedFile(true);
      const isBp = pathParam.includes('/blueprints/');
      const detectedMode: ArtifactMode = isBp ? 'blueprint' : 'action';
      setMode(detectedMode);
      setFilePath(pathParam);
      const expectedId = pathParam.replace(/\.(yaml|yml)$/, '');
      setExtractedId(expectedId);
      originalLockedIdRef.current = expectedId;
      setPrTitle(`Update ${expectedId.split('/').pop()}`);
      const slug = expectedId.toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^_+|_+$/g, '');
      const ts = Math.floor(Date.now() / 1000);
      setCustomBranchName(`update/${slug}_${ts}`);

      scenarioApi.getContent(pathParam)
        .then((res) => {
          const ver = extractVersionFromYaml(res.content);
          setVersionInput(ver);
          setCode(res.content);
          setInitialCode(res.content);
          syncMetadataFromContent(res.content, detectedMode);
        })
        .catch((err) => {
          setErrorMessage(`Không thể tải nội dung file "${pathParam}": ${err.message}`);
        });
    }
  }, [pathParam]);

  // Handle modeParam when creating new scenario
  useEffect(() => {
    if (!pathParam && modeParam && ['action', 'blueprint'].includes(modeParam) && modeParam !== mode) {
      setMode(modeParam);
      const snippet = modeParam === 'blueprint' ? defaultBlueprint : defaultAction;
      setCode(snippet);
      syncMetadataFromContent(snippet, modeParam);
    }
  }, [modeParam, pathParam]);

  // Fetch list of existing blueprints for fallback dropdown
  useEffect(() => {
    scenarioApi.getBlueprints('ALL')
      .then((bps) => {
        setExistingBlueprints(bps.map((b) => b.blueprint_id));
      })
      .catch(() => null);
  }, []);

  // Handle field changes in Blueprint Metadata Form with two-way sync
  const handleBpMetaFieldChange = <K extends keyof BlueprintMetadataState>(
    field: K,
    val: BlueprintMetadataState[K]
  ) => {
    const nextMeta: BlueprintMetadataState = { ...bpMetadata, [field]: val };
    setBpMetadata(nextMeta);

    try {
      const obj = (yaml.load(code) as any) || {};
      if (typeof obj === 'object') {
        if (nextMeta.description && nextMeta.description.trim()) {
          obj.description = nextMeta.description.trim();
        } else {
          delete obj.description;
        }

        const tags = nextMeta.compliance_tags_str
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean);

        obj.classification = {
          department: nextMeta.department.trim() || 'GENERAL',
          sensitivity_level: nextMeta.sensitivity_level,
          compliance_tags: tags,
        };

        obj.options = {
          ...(obj.options || {}),
          max_retries: Number(nextMeta.max_retries) || 0,
          global_timeout_ms: Number(nextMeta.global_timeout_ms) || 30000,
          screenshot_level: nextMeta.screenshot_level,
          browser_config: {
            ...(obj.options?.browser_config || {}),
            record_trace: nextMeta.record_trace,
            headless: Boolean(nextMeta.headless),
            viewport: {
              width: Number(nextMeta.viewport_width) || 1920,
              height: Number(nextMeta.viewport_height) || 1080,
            },
            timezone_id: nextMeta.timezone_id.trim() || 'Asia/Ho_Chi_Minh',
            ...(nextMeta.user_agent && nextMeta.user_agent.trim()
              ? { user_agent: nextMeta.user_agent.trim() }
              : {}),
          },
        };
        if (!nextMeta.user_agent?.trim() && obj.options?.browser_config && 'user_agent' in obj.options.browser_config) {
          delete obj.options.browser_config.user_agent;
        }

        if (nextMeta.fallback_blueprint_id && nextMeta.fallback_blueprint_id.trim()) {
          obj.fallback_blueprint_id = nextMeta.fallback_blueprint_id.trim();
        } else {
          delete obj.fallback_blueprint_id;
        }

        const newYaml = yaml.dump(obj, { indent: 2, lineWidth: -1, noRefs: true });
        const finalCode = applyVersionHeaderToYaml(newYaml, versionInput);
        setCode(finalCode);
      }
    } catch (err) {
      console.warn('Lỗi khi đồng bộ form sang YAML:', err);
    }
  };

  // Load symbols with Cache-Hit check and deduplication
  const loadSymbols = async (forceRefresh = false) => {
    if (!forceRefresh && stepSymbolsCache.size > 0 && actionSymbolsCache.size > 0) {
      setStepSymbols(Array.from(stepSymbolsCache.values()));
      setActionSymbols(Array.from(actionSymbolsCache.values()));
      setIsCacheHit(true);
      return;
    }

    try {
      if (forceRefresh) {
        stepSymbolsCache.clear();
        actionSymbolsCache.clear();
        await compilerApi.invalidateSymbolsCache().catch(() => null);
      }

      const [steps, actions] = await Promise.all([
        compilerApi.listStepSymbols().catch(() => []),
        compilerApi.listActionSymbols().catch(() => []),
      ]);

      // Deduplicate into cache Map by unique ID
      steps.forEach((s) => stepSymbolsCache.set(s.step_id, s));
      actions.forEach((a) => actionSymbolsCache.set(a.action_id, a));

      setStepSymbols(Array.from(stepSymbolsCache.values()));
      setActionSymbols(Array.from(actionSymbolsCache.values()));
      setIsCacheHit(false);
    } catch (err) {
      console.error('Lỗi khi tải symbols:', err);
    }
  };

  // Load JSON Schema from Backend with Cache-Hit check
  const loadBackendSchema = async (currentMode: ArtifactMode, forceRefresh = false) => {
    setIsLoadingBackend(true);
    setErrorMessage(null);
    try {
      await loadSymbols(forceRefresh);

      let jsonSchema: any;
      if (!forceRefresh && schemaCache.has(currentMode)) {
        jsonSchema = schemaCache.get(currentMode);
        setIsCacheHit(true);
      } else {
        const res = await compilerApi.getSchema(currentMode);
        jsonSchema = res.json_schema;
        schemaCache.set(currentMode, jsonSchema);
        setIsCacheHit(false);
      }

      setRawSchema(jsonSchema);
      activeSchemaRef.current = jsonSchema;
      parseSchemaToDocs(jsonSchema, currentMode);
      configureMonacoIntellisense(jsonSchema, currentMode);
    } catch (err: any) {
      console.error('Lỗi khi tải schema từ backend:', err);
      setErrorMessage(`Không thể tải schema từ backend: ${err.message}`);
    } finally {
      setIsLoadingBackend(false);
    }
  };

  useEffect(() => {
    loadBackendSchema(mode);
  }, [mode]);

  // Periodic background polling (every 20s) to keep symbols cache up to date without manual click
  useEffect(() => {
    const timer = setInterval(() => {
      Promise.all([
        compilerApi.listStepSymbols().catch(() => []),
        compilerApi.listActionSymbols().catch(() => []),
      ]).then(([steps, actions]) => {
        if (steps && steps.length > 0) {
          steps.forEach((s) => stepSymbolsCache.set(s.step_id, s));
          setStepSymbols(Array.from(stepSymbolsCache.values()));
        }
        if (actions && actions.length > 0) {
          actions.forEach((a) => actionSymbolsCache.set(a.action_id, a));
          setActionSymbols(Array.from(actionSymbolsCache.values()));
        }
      });
    }, 20000);
    return () => clearInterval(timer);
  }, []);

  // Synchronize initial metadata on mount
  useEffect(() => {
    syncMetadataFromContent(code, mode);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Clean up global Monaco YAML provider on component unmount
  useEffect(() => {
    return () => {
      if ((window as any).__monacoYamlCompletionProvider) {
        try {
          (window as any).__monacoYamlCompletionProvider.dispose();
        } catch {
          // Ignore
        }
        (window as any).__monacoYamlCompletionProvider = null;
      }
    };
  }, []);

  // Configure Monaco Editor IntelliSense with strict separation
  const configureMonacoIntellisense = (jsonSchema: any, currentMode: ArtifactMode) => {
    const monaco = monacoRef.current;
    if (!monaco || !jsonSchema) return;

    if (currentMode === 'step') {
      monaco.languages.json.jsonDefaults.setDiagnosticsOptions({
        validate: true,
        allowComments: false,
        enableSchemaRequest: false,
        schemas: [
          {
            uri: 'http://rpa-gitops-compiler/step-schema.json',
            fileMatch: ['*'],
            schema: jsonSchema,
          },
        ],
      });
    }
  };

  // Register Global Monaco YAML Completion Provider (Guaranteed SINGLE instance, No duplicates)
  const handleEditorDidMount = (editor: any, monaco: Monaco) => {
    monacoRef.current = monaco;
    editorRef.current = editor;

    // Thiết lập ký tự xuống dòng chuẩn LF (\n)
    try {
      editor.getModel()?.setEOL(monaco.editor.EndOfLineSequence.LF);
    } catch {
      // Ignore
    }

    // Hiển thị highlight cảnh báo dòng ID bất biến (không chặn phím lúc gõ, kiểm tra ở bước Validate / Tạo PR)
    updateLockedDecorations();

    // Đo đạc lại phông chữ khi web font JetBrains Mono nạp xong, khắc phục triệt để lỗi lệch con trỏ với ký tự
    if (typeof document !== 'undefined' && document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => {
        try {
          monaco.editor.remeasureFonts();
        } catch {
          // Ignore
        }
      });
    }
    setTimeout(() => {
      try {
        monaco.editor.remeasureFonts();
        editor.layout();
      } catch {
        // Ignore
      }
    }, 150);

    // Dispose old provider before registering new one to avoid duplicate suggestions
    if ((window as any).__monacoYamlCompletionProvider) {
      try {
        (window as any).__monacoYamlCompletionProvider.dispose();
      } catch {
        // Ignore
      }
      (window as any).__monacoYamlCompletionProvider = null;
    }

    (window as any).__monacoYamlCompletionProvider = monaco.languages.registerCompletionItemProvider('yaml', {
      provideCompletionItems: (model: any, position: any) => {
        try {
          const activeMode = activeModeRef.current;
          if (activeMode === 'step') return { suggestions: [] };

          const lineContent = model.getLineContent(position.lineNumber);
          const textBeforeCursor = lineContent.substring(0, position.column - 1);
          const trimmedBefore = textBeforeCursor.trim();
          const suggestions: any[] = [];

          const normalizeId = (id: string) =>
            id.replace(/^["']|["']$/g, '').trim().replace(/\\/g, '/').replace(/\.(json|yaml|yml)$/, '');

          const currentLineIndent = lineContent.match(/^\s*/)?.[0].length || 0;
          const isCurrentLineListBullet = trimmedBefore.startsWith('-') || trimmedBefore === '-';

          // Detect enclosing step_id / action_id and whether we are inside with: or data_mapping:
          let enclosingStepId = '';
          let enclosingActionId = '';
          let isInsideWithBlock = false;
          let isInsideDataMappingBlock = false;

          if (!isCurrentLineListBullet) {
            const startScanLine = Math.max(1, position.lineNumber - 35);
            for (let l = position.lineNumber; l >= startScanLine; l--) {
              const lText = model.getLineContent(l);
              const lTrim = lText.trim();
              const lIndent = lText.match(/^\s*/)?.[0].length || 0;

              // Boundary check: If we hit an item boundary line above current line, stop scanning block
              if (l < position.lineNumber && lTrim.startsWith('-')) {
                if (!enclosingStepId && lText.includes('step_id:')) {
                  const match = lText.match(/step_id:\s*([^\s#]+)/);
                  if (match && match[1]) enclosingStepId = match[1].replace(/["']/g, '').trim();
                }
                if (!enclosingActionId && lText.includes('action_id:')) {
                  const match = lText.match(/action_id:\s*([^\s#]+)/);
                  if (match && match[1]) enclosingActionId = match[1].replace(/["']/g, '').trim();
                }
                break;
              }

              if (!isInsideWithBlock && (lTrim.startsWith('with:') || lText.includes('with:'))) {
                if (currentLineIndent > lIndent) {
                  isInsideWithBlock = true;
                }
              }

              if (!isInsideDataMappingBlock && (lTrim.startsWith('data_mapping:') || lText.includes('data_mapping:'))) {
                if (currentLineIndent > lIndent) {
                  isInsideDataMappingBlock = true;
                }
              }

              if (!enclosingStepId && lText.includes('step_id:')) {
                const match = lText.match(/step_id:\s*([^\s#]+)/);
                if (match && match[1]) enclosingStepId = match[1].replace(/["']/g, '').trim();
              }
              if (!enclosingActionId && lText.includes('action_id:')) {
                const match = lText.match(/action_id:\s*([^\s#]+)/);
                if (match && match[1]) enclosingActionId = match[1].replace(/["']/g, '').trim();
              }
            }
          }

          // If action_id not found above, scan slightly downwards within the current item block
          if (!enclosingActionId && activeMode === 'blueprint') {
            const endScanLine = Math.min(model.getLineCount(), position.lineNumber + 15);
            for (let l = position.lineNumber + 1; l <= endScanLine; l++) {
              const lText = model.getLineContent(l);
              const lTrim = lText.trim();
              if (lTrim.startsWith('- name:') || lTrim.startsWith('- step_order:')) break;
              if (lText.includes('action_id:')) {
                const match = lText.match(/action_id:\s*([^\s#]+)/);
                if (match && match[1]) {
                  enclosingActionId = match[1].replace(/["']/g, '').trim();
                  break;
                }
              }
            }
          }

          // Find target symbol objects
          const targetStep = enclosingStepId
            ? stepSymbolsRef.current.find((s) => {
                const normS = normalizeId(s.step_id);
                const normEnc = normalizeId(enclosingStepId);
                return normS === normEnc || normS.endsWith(normEnc) || normEnc.endsWith(normS);
              })
            : null;

          const targetAction = enclosingActionId
            ? actionSymbolsRef.current.find((a) => {
                const normA = normalizeId(a.action_id);
                const normEnc = normalizeId(enclosingActionId);
                return normA === normEnc || normA.endsWith(normEnc) || normEnc.endsWith(normA);
              })
            : null;

          // Determine replace range for clean autocomplete insertion
          const wordInfo = model.getWordUntilPosition(position);
          const startCol = Math.max(1, Math.min(wordInfo.startColumn, position.column));
          const replaceRange = new monaco.Range(
            position.lineNumber,
            startCol,
            position.lineNumber,
            position.column
          );

          // ==========================================
          // 1. ACTION YAML CONTEXTUAL INTELLISENSE
          // ==========================================
          if (activeMode === 'action') {
          // Extract declared Action inputs
          const fullDocText = model.getValue();
          const declaredActionInputs: string[] = [];
          const inputSection = fullDocText.match(/inputs:\s*\n((?:\s*-\s*[^\n]+\n)+)/);
          if (inputSection && inputSection[1]) {
            inputSection[1].split('\n').forEach((l: string) => {
              const m = l.match(/-\s*["']?([a-zA-Z0-9_]+)["']?/);
              if (m && m[1]) declaredActionInputs.push(m[1].trim());
            });
          }

          // Suggest step_ids when cursor is after "step_id:"
          if (trimmedBefore.includes('step_id:') || trimmedBefore.endsWith('step_id:')) {
            stepSymbolsRef.current.forEach((s) => {
              const varsHint = s.required_vars.length > 0 ? ` (cần: ${s.required_vars.join(', ')})` : '';
              suggestions.push({
                label: s.step_id,
                kind: monaco.languages.CompletionItemKind.Reference,
                insertText: ` ${s.step_id}`,
                detail: `[Step: ${s.type}]${varsHint}`,
                documentation: s.description || `Step ${s.step_id} trong GitOps repository`,
              });
            });
            return { suggestions };
          }

          // Suggest variables when inside {{ ... }} or after inputs.
          if (textBeforeCursor.includes('{{') || trimmedBefore.includes('inputs.') || trimmedBefore.endsWith('inputs')) {
            declaredActionInputs.forEach((inp) => {
              suggestions.push({
                label: `inputs.${inp}`,
                kind: monaco.languages.CompletionItemKind.Variable,
                insertText: textBeforeCursor.includes('{{') ? `inputs.${inp}` : `{{ inputs.${inp} }}`,
                detail: `[Action Input] ${inp}`,
                documentation: `Biến đầu vào của Action`,
              });
            });
            return { suggestions };
          }

          // Suggest dynamic placeholder keys under "with:"
          if (!isCurrentLineListBullet && targetStep && targetStep.required_vars.length > 0 && (isInsideWithBlock || trimmedBefore.endsWith('with:'))) {
            // Full with: block suggestion
            if (trimmedBefore.endsWith('with:') || trimmedBefore === 'with') {
              const fullWithLines = targetStep.required_vars.map((v) => `        ${v}: "{{ inputs.${v} }}"`).join('\n');
              suggestions.push({
                label: 'with (tất cả biến)',
                kind: monaco.languages.CompletionItemKind.Snippet,
                insertText: `with:\n${fullWithLines}`,
                detail: `Tự động điền ${targetStep.required_vars.length} biến của ${targetStep.step_id}`,
                documentation: `Tự động tạo toàn bộ các trường biến cho Step: ${targetStep.required_vars.join(', ')}`,
              });
            }

            // Individual variable suggestions
            targetStep.required_vars.forEach((varName) => {
              suggestions.push({
                label: varName,
                kind: monaco.languages.CompletionItemKind.Variable,
                insertText: `${varName}: "{{ inputs.${varName} }}"`,
                detail: `Biến đầu vào của: ${targetStep.step_id}`,
                documentation: `Biến placeholder trích xuất tự động từ file ${targetStep.step_id}.json`,
              });
            });
          }

          // Suggest is_commit boolean values
          if (trimmedBefore.endsWith('is_commit:') || trimmedBefore.endsWith('is_commit: ')) {
            return {
              suggestions: [
                { label: 'true', kind: monaco.languages.CompletionItemKind.Value, insertText: ' true', documentation: 'Đánh dấu điểm chốt giao dịch để kích hoạt Saga Rollback' },
                { label: 'false', kind: monaco.languages.CompletionItemKind.Value, insertText: ' false', documentation: 'Không phải điểm commit' },
              ],
            };
          }

          // Root Action fields (Column <= 4)
          if (position.column <= 4 && !lineContent.includes('  -') && !lineContent.includes('    ')) {
            suggestions.push(
              { label: 'action_id', kind: monaco.languages.CompletionItemKind.Property, insertText: 'action_id: domains/pizza/actions/', detail: 'ID định danh của Action', documentation: 'Định danh duy nhất của Action (khớp với tên file YAML)' },
              { label: 'description', kind: monaco.languages.CompletionItemKind.Property, insertText: 'description: ""', detail: 'Mô tả Action', documentation: 'Mô tả chi tiết mục tiêu của Action' },
              { label: 'inputs', kind: monaco.languages.CompletionItemKind.Property, insertText: 'inputs:\n  - ', detail: 'Biến đầu vào', documentation: 'Danh sách tên các biến đầu vào cho Action' },
              { label: 'outputs', kind: monaco.languages.CompletionItemKind.Property, insertText: 'outputs:\n  - ', detail: 'Biến kết quả', documentation: 'Danh sách tên biến kết quả xuất ra ngoài' },
              { label: 'interceptors', kind: monaco.languages.CompletionItemKind.Property, insertText: 'interceptors:\n  - step_id: \n    with: {}', detail: 'Bẫy ngầm Interceptors', documentation: 'Bẫy ngầm xử lý popup, quảng cáo bất ngờ' },
              { label: 'steps', kind: monaco.languages.CompletionItemKind.Property, insertText: 'steps:\n  - step_order: 1\n    step_id: \n    with: {}\n    assign_to: ', detail: 'Danh sách Steps', documentation: 'Danh sách các bước thực thi nguyên tử (tối thiểu 1 bước)' },
              { label: 'mock_outputs', kind: monaco.languages.CompletionItemKind.Property, insertText: 'mock_outputs:\n  ', detail: 'Dữ liệu ảo cho Dry-Run', documentation: 'Định nghĩa giá trị ảo cho biến output khi dry-run bỏ qua is_commit' },
              { label: 'assertions', kind: monaco.languages.CompletionItemKind.Property, insertText: 'assertions:\n  - that:\n      - ""\n    fail_msg: ""', detail: 'Khẳng định kiểm tra', documentation: 'Tòa án phán xét sự thành công của Action' }
            );
          }

          // Step item properties
          suggestions.push(
            { label: 'step_order', kind: monaco.languages.CompletionItemKind.Field, insertText: 'step_order: 1', detail: 'Thứ tự bước', documentation: 'Số thứ tự thực hiện trong Action (1, 2, 3...)' },
            { label: 'step_id', kind: monaco.languages.CompletionItemKind.Field, insertText: 'step_id: ', detail: 'Đường dẫn Step JSON', documentation: 'Đường dẫn trỏ đến file Step nguyên tử' },
            { label: 'with', kind: monaco.languages.CompletionItemKind.Field, insertText: 'with:\n      ', detail: 'Biến truyền vào Step (Map)', documentation: 'Các biến được truyền vào Step theo dạng key: value' },
            { label: 'assign_to', kind: monaco.languages.CompletionItemKind.Field, insertText: 'assign_to: ', detail: 'Lưu kết quả', documentation: 'Lưu dữ liệu cào được từ Step vào biến cục bộ (Local Scope)' },
            { label: 'register', kind: monaco.languages.CompletionItemKind.Field, insertText: 'register: ', detail: 'Lưu toàn bộ object StepResult', documentation: 'Lưu status, error_code, data vào biến định danh' },
            { label: 'is_commit', kind: monaco.languages.CompletionItemKind.Field, insertText: 'is_commit: true', detail: 'Điểm chốt Commit', documentation: 'Đánh dấu điểm chốt (duy nhất 1 điểm trong 1 Action)' },
            { label: 'when', kind: monaco.languages.CompletionItemKind.Field, insertText: 'when:\n      - ""', detail: 'Điều kiện chạy', documentation: 'Nếu điều kiện False, Step sẽ bị SKIPPED' },
            { label: 'failed_when', kind: monaco.languages.CompletionItemKind.Field, insertText: 'failed_when:\n      - ""', detail: 'Ghi đè lỗi', documentation: 'Biểu thức xác định khi nào Step coi là lỗi' },
            { label: 'loop', kind: monaco.languages.CompletionItemKind.Field, insertText: 'loop: "{{ inputs.items }}"', detail: 'Vòng lặp', documentation: 'Mảng hoặc biểu thức lấy danh sách để lặp' },
            { label: 'loop_control', kind: monaco.languages.CompletionItemKind.Field, insertText: 'loop_control:\n      loop_var: item\n      index_var: loop_index\n      delay: 500', detail: 'Tinh chỉnh vòng lặp', documentation: 'Đổi tên biến item, index, thời gian nghỉ giữa các vòng lặp' }
          );
        }

        // ==========================================
        // 2. BLUEPRINT YAML CONTEXTUAL INTELLISENSE
        // ==========================================
        else if (activeMode === 'blueprint') {
          // Dynamic Blueprint Context Parser
          const fullDocText = model.getValue();
          const declaredActions: { name: string; action_id: string; outputs: string[] }[] = [];
          const declaredBlueprintInputs: string[] = [];

          // 1. Extract all actions (init, process, end) declared in the blueprint
          const actionBlockRegex = /-\s+name:\s*["']?([^"'\n]+)["']?[\s\S]*?action_id:\s*["']?([^"'\s\n#]+)["']?/g;
          let actMatch: RegExpExecArray | null;
          while ((actMatch = actionBlockRegex.exec(fullDocText)) !== null) {
            const actName = actMatch[1].trim();
            const actId = actMatch[2].trim();
            const foundSym = actionSymbolsRef.current.find(
              (a) =>
                normalizeId(a.action_id) === normalizeId(actId) ||
                normalizeId(a.action_id).endsWith(normalizeId(actId)) ||
                normalizeId(actId).endsWith(normalizeId(a.action_id))
            );
            declaredActions.push({
              name: actName,
              action_id: actId,
              outputs: foundSym ? foundSym.outputs : [],
            });
          }

          // 2. Extract all inputs declared in the blueprint
          const inputSection = fullDocText.match(/inputs:\s*\n((?:\s*-\s*[^\n]+\n)+)/);
          if (inputSection && inputSection[1]) {
            inputSection[1].split('\n').forEach((l: string) => {
              const m = l.match(/-\s*["']?([a-zA-Z0-9_]+)["']?/);
              if (m && m[1]) declaredBlueprintInputs.push(m[1].trim());
            });
          }

          // 3. Detect if cursor is inside assertions / that: block
          let isInsideAssertionsBlock = false;
          for (let l = position.lineNumber; l >= Math.max(1, position.lineNumber - 25); l--) {
            const lTrim = model.getLineContent(l).trim();
            if (lTrim.startsWith('assertions:')) {
              isInsideAssertionsBlock = true;
              break;
            }
            if (l < position.lineNumber && (lTrim.startsWith('actions:') || lTrim.startsWith('options:') || lTrim.startsWith('classification:'))) {
              break;
            }
          }

          // Context Flags
          const isInsideJinja = textBeforeCursor.includes('{{');
          const isTypingOutputs = trimmedBefore.includes('outputs') || trimmedBefore.endsWith('outputs.');
          const isTypingInputs = trimmedBefore.includes('inputs') || trimmedBefore.endsWith('inputs.');
          const isInsideAssertionCondition = isInsideAssertionsBlock || trimmedBefore.includes('that:') || lineContent.includes('that:');

          // ========================================================
          // A. EXPRESSION & VARIABLE INTELLISENSE (Outputs / Inputs)
          // ========================================================
          if (isInsideAssertionCondition || isInsideJinja || isTypingOutputs || isTypingInputs) {
            // Suggest all Action Outputs
            declaredActions.forEach((act) => {
              if (act.outputs && act.outputs.length > 0) {
                act.outputs.forEach((outKey) => {
                  const fullOutputVar = `outputs.${act.name}.${outKey}`;

                  // In assertions: Suggest comparison expressions
                  if (isInsideAssertionCondition) {
                    suggestions.push({
                      label: `${fullOutputVar} == ''`,
                      kind: monaco.languages.CompletionItemKind.Snippet,
                      insertText: `"${fullOutputVar} == '${outKey === 'text_banner' ? '🎉 Order submitted successfully!' : ''}'"`,
                      detail: `[Biểu thức so sánh] Output '${outKey}' của Action '${act.name}'`,
                      documentation: `So sánh kết quả '${outKey}' được tạo ra từ action ${act.action_id}`,
                    });
                  }

                  // Raw variable suggestion
                  suggestions.push({
                    label: fullOutputVar,
                    kind: monaco.languages.CompletionItemKind.Variable,
                    insertText: isInsideJinja || isInsideAssertionCondition ? fullOutputVar : `{{ ${fullOutputVar} }}`,
                    detail: `[Action Output] '${outKey}' từ '${act.name}'`,
                    documentation: `Biến output trích xuất từ Action ${act.action_id}`,
                  });
                });
              } else {
                // Fallback action namespace
                suggestions.push({
                  label: `outputs.${act.name}`,
                  kind: monaco.languages.CompletionItemKind.Module,
                  insertText: `outputs.${act.name}.`,
                  detail: `[Action Output Namespace] '${act.name}'`,
                  documentation: `Không gian biến output của Action ${act.action_id}`,
                });
              }
            });

            // Suggest all Blueprint Intent Inputs
            declaredBlueprintInputs.forEach((inp) => {
              const fullInputVar = `inputs.${inp}`;
              suggestions.push({
                label: fullInputVar,
                kind: monaco.languages.CompletionItemKind.Variable,
                insertText: isInsideJinja || isInsideAssertionCondition ? fullInputVar : `{{ ${fullInputVar} }}`,
                detail: `[Blueprint Input] ${inp}`,
                documentation: `Biến đầu vào từ Intent của Blueprint`,
              });
            });

            // If in an expression, return immediately to avoid schema keyword pollution
            if (isInsideJinja || isTypingOutputs || isTypingInputs || isInsideAssertionCondition) {
              return { suggestions };
            }
          }

          // Suggest action_ids when cursor is after "action_id:"
          if (trimmedBefore.includes('action_id:') || trimmedBefore.endsWith('action_id:')) {
            actionSymbolsRef.current.forEach((a) => {
              const inputsHint = a.inputs.length > 0 ? ` (inputs: ${a.inputs.join(', ')})` : '';
              const outputsHint = a.outputs.length > 0 ? ` [outputs: ${a.outputs.join(', ')}]` : '';
              suggestions.push({
                label: a.action_id,
                kind: monaco.languages.CompletionItemKind.Reference,
                insertText: textBeforeCursor.endsWith(' ') ? a.action_id : ` ${a.action_id}`,
                detail: `[Action]${inputsHint}${outputsHint}`,
                documentation: a.description || `Action ${a.action_id} trong GitOps repository`,
              });
            });
            return { suggestions };
          }

          // Suggest dynamic input mapping under "data_mapping:"
          if (!isCurrentLineListBullet && targetAction && targetAction.inputs.length > 0 && (isInsideDataMappingBlock || trimmedBefore.endsWith('data_mapping:'))) {
            // Full data_mapping block suggestion
            if (trimmedBefore.endsWith('data_mapping:') || trimmedBefore === 'data_mapping') {
              const fullMappingLines = targetAction.inputs.map((k) => `        ${k}: "{{ inputs.${k} }}"`).join('\n');
              suggestions.push({
                label: 'data_mapping (tất cả inputs)',
                kind: monaco.languages.CompletionItemKind.Snippet,
                insertText: `data_mapping:\n${fullMappingLines}`,
                detail: `Tự động ánh xạ toàn bộ ${targetAction.inputs.length} inputs của ${targetAction.action_id}`,
                documentation: `Tự động tạo các trường: ${targetAction.inputs.join(', ')}`,
              });
            }

            // Individual input suggestions
            targetAction.inputs.forEach((inputKey) => {
              suggestions.push({
                label: inputKey,
                kind: monaco.languages.CompletionItemKind.Variable,
                insertText: `${inputKey}: "{{ inputs.${inputKey} }}"`,
                detail: `Input của Action: ${targetAction.action_id}`,
                documentation: `Kế thừa biến ${inputKey} từ Intent tổng của Blueprint xuống Action`,
              });
            });
          }

          // Enums for Blueprint
          if (trimmedBefore.endsWith('sensitivity_level:')) {
            return {
              suggestions: [
                { label: 'LOW', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "LOW"', documentation: 'Mức độ nhạy cảm thấp (an toàn)' },
                { label: 'MEDIUM', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "MEDIUM"', documentation: 'Mức độ trung bình' },
                { label: 'HIGH', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "HIGH"', documentation: 'Mức độ cao' },
                { label: 'CRITICAL', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "CRITICAL"', documentation: 'Mức độ tối quan trọng' },
              ],
            };
          }

          if (trimmedBefore.endsWith('rollback_behavior:')) {
            return {
              suggestions: [
                { label: 'SKIP', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "SKIP"', documentation: 'Bỏ qua bước này khi rollback, tiếp tục lùi' },
                { label: 'COMPENSATE', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "COMPENSATE"', documentation: 'Gọi action dọn dẹp (compensate) khi rollback' },
                { label: 'FATAL_BARRIER', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "FATAL_BARRIER"', documentation: 'Rào cản chết người: Dừng ngay lập tức vì không thể vãn hồi' },
              ],
            };
          }

          if (trimmedBefore.endsWith('business_error:')) {
            return {
              suggestions: [
                { label: 'STOP', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "STOP"', documentation: 'Dừng quy trình khi gặp lỗi nghiệp vụ' },
                { label: 'ROLLBACK', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "ROLLBACK"', documentation: 'Kích hoạt Saga Rollback quay ngược lại để dọn rác' },
                { label: 'IGNORE', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "IGNORE"', documentation: 'Bỏ qua lỗi nghiệp vụ và chạy tiếp' },
              ],
            };
          }

          if (trimmedBefore.endsWith('system_error:')) {
            return {
              suggestions: [
                { label: 'STOP', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "STOP"', documentation: 'Dừng quy trình khi gặp lỗi hệ thống' },
                { label: 'FALLBACK', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "FALLBACK"', documentation: 'Chuyển sang chạy fallback_blueprint_id' },
              ],
            };
          }

          if (trimmedBefore.endsWith('record_trace:')) {
            return {
              suggestions: [
                { label: 'retain-on-failure', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "retain-on-failure"', documentation: 'Chỉ lưu trace zip khi chạy lỗi' },
                { label: 'always', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "always"', documentation: 'Luôn lưu file trace' },
                { label: 'none', kind: monaco.languages.CompletionItemKind.EnumMember, insertText: ' "none"', documentation: 'Không lưu trace' },
              ],
            };
          }

          // Root Blueprint fields (Column <= 4)
          if (position.column <= 4 && !lineContent.includes('  -') && !lineContent.includes('    ')) {
            suggestions.push(
              { label: 'blueprint_id', kind: monaco.languages.CompletionItemKind.Property, insertText: 'blueprint_id: domains/pizza/blueprints/', detail: 'ID Blueprint', documentation: 'Định danh duy nhất của Blueprint' },
              { label: 'description', kind: monaco.languages.CompletionItemKind.Property, insertText: 'description: ""', detail: 'Mô tả', documentation: 'Mô tả chi tiết kịch bản quy trình' },
              { label: 'inputs', kind: monaco.languages.CompletionItemKind.Property, insertText: 'inputs:\n  - ', detail: 'Biến đầu vào', documentation: 'Danh sách các trường Intent tổng đầu vào' },
              { label: 'outputs', kind: monaco.languages.CompletionItemKind.Property, insertText: 'outputs:\n  - ', detail: 'Biến đầu ra', documentation: 'Danh sách các trường kết quả toàn kịch bản' },
              { label: 'classification', kind: monaco.languages.CompletionItemKind.Property, insertText: 'classification:\n  department: "GENERAL"\n  sensitivity_level: "LOW"\n  compliance_tags: []', detail: 'Phân loại', documentation: 'Phòng ban và mức độ nhạy cảm' },
              { label: 'options', kind: monaco.languages.CompletionItemKind.Property, insertText: 'options:\n  max_retries: 2\n  global_timeout_ms: 60000\n  screenshot_level: "on_fail"\n  browser_config:\n    headless: true\n    record_trace: "retain-on-failure"\n    viewport:\n      width: 1920\n      height: 1080\n    timezone_id: "Asia/Ho_Chi_Minh"', detail: 'Cấu hình', documentation: 'Cấu hình thực thi Timeout, Retry, Browser' },
              { label: 'fallback_blueprint_id', kind: monaco.languages.CompletionItemKind.Property, insertText: 'fallback_blueprint_id: domains/pizza/blueprints/', detail: 'Blueprint dự phòng', documentation: 'Blueprint dự phòng khi sập Circuit Breaker' },
              { label: 'actions', kind: monaco.languages.CompletionItemKind.Property, insertText: 'actions:\n  init: []\n  process:\n    - name: ""\n      action_id: \n      data_mapping: {}\n  end: []', detail: 'Actions (init, process, end)', documentation: 'Cấu trúc 3 giai đoạn của Blueprint' },
              { label: 'assertions', kind: monaco.languages.CompletionItemKind.Property, insertText: 'assertions:\n  - that:\n      - ""\n    fail_msg: ""', detail: 'Khẳng định toàn cục', documentation: 'Kiểm tra điều kiện thành công tổng thể' }
            );
          }

          // Action Step properties
          const hasDash = trimmedBefore.endsWith('-') || trimmedBefore.endsWith('- ');
          const actionSnippetInsert = hasDash
            ? (trimmedBefore.endsWith(' ') ? 'name: "${1:step_name}"\n  action_id: ${2:domains/pizza/actions/FILL_FORM}\n  data_mapping:\n    ${3}' : ' name: "${1:step_name}"\n  action_id: ${2:domains/pizza/actions/FILL_FORM}\n  data_mapping:\n    ${3}')
            : '- name: "${1:step_name}"\n  action_id: ${2:domains/pizza/actions/FILL_FORM}\n  data_mapping:\n    ${3}';

          suggestions.push(
            {
              label: 'action (mẫu Action mới)',
              filterText: 'action name',
              kind: monaco.languages.CompletionItemKind.Snippet,
              insertText: actionSnippetInsert,
              insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
              detail: 'Mẫu khai báo Action hoàn chỉnh trong Blueprint',
              documentation: 'Chèn khối Action gồm name, action_id và data_mapping',
            },
            { label: 'name', kind: monaco.languages.CompletionItemKind.Field, insertText: 'name: ""', detail: 'Tên bước', documentation: 'Tên định danh mô tả bước' },
            { label: 'action_id', kind: monaco.languages.CompletionItemKind.Field, insertText: 'action_id: ', detail: 'Đường dẫn Action YAML', documentation: 'Đường dẫn trỏ đến file Action YAML' },
            { label: 'data_mapping', kind: monaco.languages.CompletionItemKind.Field, insertText: 'data_mapping:\n        ', detail: 'Ánh xạ dữ liệu', documentation: 'Truyền biến từ Intent tổng xuống Action' },
            { label: 'on_error', kind: monaco.languages.CompletionItemKind.Field, insertText: 'on_error:\n        business_error: "ROLLBACK"\n        system_error: "STOP"', detail: 'Xử lý lỗi', documentation: 'Chiến lược xử lý lỗi' },
            { label: 'rollback_behavior', kind: monaco.languages.CompletionItemKind.Field, insertText: 'rollback_behavior: "COMPENSATE"', detail: 'Hành vi Rollback', documentation: 'SKIP, COMPENSATE hoặc FATAL_BARRIER' },
            { label: 'compensate', kind: monaco.languages.CompletionItemKind.Field, insertText: 'compensate:\n        name: ""\n        action_id: \n        data_mapping: {}', detail: 'Bồi hoàn bù trừ', documentation: 'Action dọn rác được gọi khi Saga Rollback' }
          );
        }

        return { suggestions };
      } catch (err) {
        console.warn('Lỗi khi cung cấp gợi ý Monaco autocomplete:', err);
        return { suggestions: [] };
      }
    },
  });

    if (rawSchema) {
      configureMonacoIntellisense(rawSchema, mode);
    }
  };

  // Parse Pydantic JSON Schema into structured documentation
  const parseSchemaToDocs = (schema: any, currentMode: ArtifactMode) => {
    if (!schema) return;
    const docs: DynamicFieldDoc[] = [];

    if (currentMode === 'step') {
      const defs = schema.$defs || schema.definitions || {};
      const stepTypes: string[] = [];
      for (const defObj of Object.values<any>(defs)) {
        if (defObj.properties && defObj.properties.type) {
          const typeProp = defObj.properties.type;
          if (typeProp.enum) stepTypes.push(...typeProp.enum);
          else if (typeProp.const) stepTypes.push(typeProp.const);
        }
      }

      docs.push({
        name: 'type',
        type: 'enum string',
        req: true,
        desc: 'Loại thao tác Step (Gợi ý tự động khi gõ trong JSON Editor):',
        enumValues: stepTypes.length > 0 ? stepTypes : [
          'goto', 'click', 'fill', 'select', 'hover', 'keypress',
          'extract', 'extract_list', 'wait_for_element', 'wait_for_url',
          'sleep', 'goback', 'dialog', 'clipboard', 'interceptor'
        ],
      });
      docs.push({
        name: 'step_id',
        type: 'string',
        req: true,
        desc: 'Định danh duy nhất của Step (tự động khớp tên file .json trong GitOps)',
      });
      docs.push({
        name: 'locator_strategy',
        type: 'LocatorStrategy',
        req: true,
        desc: 'Chiến lược định vị UI: target (physical, semantic, text), ancestry_chain, iframe_chain',
      });
      docs.push({
        name: 'timeout_ms',
        type: 'integer (ms)',
        req: false,
        desc: 'Thời gian chờ tối đa (ms) trước khi quăng lỗi Timeout (default: 5000)',
      });
      docs.push({
        name: 'force_interaction',
        type: 'boolean',
        req: false,
        desc: 'Ép Playwright tương tác bỏ qua kiểm tra phần tử bị che khuất (default: false)',
      });
      docs.push({
        name: 'extract_target',
        type: 'ExtractTarget',
        req: false,
        desc: 'Dành cho Step extract / extract_list: { target_type: "text" | "attribute", attribute_name?: string }',
      });
    } else {
      const props = schema.properties || {};
      const requiredList: string[] = schema.required || [];

      for (const [key, propObj] of Object.entries<any>(props)) {
        const isReq = requiredList.includes(key);
        let typeStr = propObj.type || (propObj.$ref ? propObj.$ref.split('/').pop() : 'any');
        if (propObj.anyOf) {
          typeStr = propObj.anyOf.map((t: any) => t.type || (t.$ref ? t.$ref.split('/').pop() : 'any')).join(' | ');
        }
        docs.push({
          name: key,
          type: typeStr,
          req: isReq,
          desc: propObj.description || (propObj.title ? `Trường ${propObj.title}` : 'Thuộc tính cấu hình'),
          enumValues: propObj.enum,
        });
      }
    }
    setSchemaDocs(docs);
  };

  // Synchronize ID -> File Path & PR Details automatically
  const syncMetadataFromContent = (content: string, currentMode: ArtifactMode) => {
    try {
      let idFound = '';
      if (currentMode === 'step') {
        const obj = JSON.parse(content);
        idFound = obj.step_id || obj.id || '';
      } else {
        const obj = yaml.load(content) as any;
        if (obj && typeof obj === 'object') {
          if (currentMode === 'action') {
            idFound = obj.action_id || obj.id || '';
          } else if (currentMode === 'blueprint') {
            idFound = obj.blueprint_id || obj.id || '';
            setBpMetadata({
              description: typeof obj.description === 'string' ? obj.description : '',
              department: obj.classification?.department || 'GENERAL',
              sensitivity_level: obj.classification?.sensitivity_level || 'LOW',
              compliance_tags_str: Array.isArray(obj.classification?.compliance_tags)
                ? obj.classification.compliance_tags.join(', ')
                : '',
              max_retries: typeof obj.options?.max_retries === 'number' ? obj.options.max_retries : 1,
              global_timeout_ms: typeof obj.options?.global_timeout_ms === 'number' ? obj.options.global_timeout_ms : 60000,
              screenshot_level: obj.options?.screenshot_level || 'on_fail',
              record_trace: obj.options?.browser_config?.record_trace || 'retain-on-failure',
              headless: obj.options?.browser_config?.headless !== undefined ? Boolean(obj.options.browser_config.headless) : true,
              viewport_width: typeof obj.options?.browser_config?.viewport?.width === 'number' ? obj.options.browser_config.viewport.width : 1920,
              viewport_height: typeof obj.options?.browser_config?.viewport?.height === 'number' ? obj.options.browser_config.viewport.height : 1080,
              timezone_id: obj.options?.browser_config?.timezone_id || 'Asia/Ho_Chi_Minh',
              user_agent: obj.options?.browser_config?.user_agent || '',
              fallback_blueprint_id: typeof obj.fallback_blueprint_id === 'string' ? obj.fallback_blueprint_id : '',
            });
          }
        }
      }

      // Sync version if user edited the comment in Monaco
      const detectedVer = extractVersionFromYaml(content);
      if (detectedVer && detectedVer !== versionInput) {
        setVersionInput(detectedVer);
      }

      if (isLockedFile && filePath) {
        const expectedId = filePath.replace(/\.(yaml|yml)$/, '');
        setExtractedId(expectedId);
        return;
      }

      if (idFound && typeof idFound === 'string') {
        const cleanId = idFound.trim().replace(/^[\/\\]+/, '');
        setExtractedId(cleanId);

        // Derive target file path matching compiler expectation
        const ext = '.yaml';
        const targetPath = cleanId.endsWith(ext) ? cleanId : `${cleanId}${ext}`;
        setFilePath(targetPath);

        // Suggest branch name & PR title
        const baseName = cleanId.split('/').pop() || cleanId;
        setPrTitle(`Add ${currentMode} ${baseName}`);
        const slug = cleanId.toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^_+|_+$/g, '');
        const ts = Math.floor(Date.now() / 1000);
        setCustomBranchName(`feature/${slug}_${ts}`);
      }
    } catch (err) { console.error('SYNC METADATA ERROR:', err, 'yaml.load is:', typeof yaml.load);
      // Content may be mid-typing, keep current state
    }
  };

  // Handle editor changes: Chỉ cập nhật code thuần túy, không re-parse liên tục làm đơ Monaco
  const handleEditorChange = (value: string | undefined) => {
    const val = value || '';
    setCode(val);

    // Debounce metadata sync chỉ cho kịch bản mới (để gợi ý đường dẫn file & PR title)
    // Tuyệt đối không gọi syncMetadataFromContent đồng bộ mỗi phím gõ
    if (!isLockedFile) {
      if (syncTimeoutRef.current) clearTimeout(syncTimeoutRef.current);
      syncTimeoutRef.current = setTimeout(() => {
        syncMetadataFromContent(val, mode);
      }, 800);
    }
  };

  // Switch mode
  const handleModeSwitch = (newMode: ArtifactMode) => {
    setMode(newMode);
    setValidationResult(null);
    setErrorMessage(null);
    setCreatedPR(null);

    let defaultSnippet = '';
    if (newMode === 'step') {
      defaultSnippet = defaultStep;
    } else if (newMode === 'action') {
      defaultSnippet = defaultAction;
    } else {
      defaultSnippet = defaultBlueprint;
    }

    setCode(defaultSnippet);
    syncMetadataFromContent(defaultSnippet, newMode);
  };

  // Validate artifact with Compiler API
  const handleValidate = async () => {
    setIsValidating(true);
    setValidationResult(null);
    setErrorMessage(null);
    setCreatedPR(null);

    // Kiểm tra ID bất biến trước khi gọi API validate
    if (isLockedFile && originalLockedIdRef.current) {
      let parsed: any = null;
      try {
        parsed = mode === 'step' ? JSON.parse(code) : yaml.load(code);
      } catch {
        // Syntax error sẽ được bắt ngay bên dưới
      }
      if (parsed && typeof parsed === 'object') {
        const currentId = mode === 'blueprint' ? parsed.blueprint_id : mode === 'action' ? parsed.action_id : parsed.step_id;
        if (currentId && currentId !== originalLockedIdRef.current) {
          setValidationResult({
            is_valid: false,
            schema_type: mode === 'blueprint' ? 'BlueprintSchema' : mode === 'action' ? 'ActionSchema' : 'StepSchema',
            message: `Không được phép thay đổi ID kịch bản (ID gốc: "${originalLockedIdRef.current}", ID hiện tại: "${currentId}").`,
            errors: [`ID bất biến bị thay đổi: "${currentId}" khác với ID gốc "${originalLockedIdRef.current}". Vui lòng giữ nguyên ID gốc để bảo toàn liên kết kịch bản.`],
            warnings: [],
          });
          setIsValidating(false);
          return;
        }
      }
    }

    try {
      let payload: any;
      if (mode === 'step') {
        try {
          payload = JSON.parse(code);
        } catch (e: any) {
          setValidationResult({
            is_valid: false,
            schema_type: 'StepSchema',
            message: `Lỗi cú pháp JSON: ${e.message}`,
            errors: [e.message],
            warnings: [],
          });
          setIsValidating(false);
          return;
        }
        const res = await compilerApi.validateStep(payload);
        setValidationResult(res);
      } else if (mode === 'action') {
        try {
          yaml.load(code);
        } catch (e: any) {
          setValidationResult({
            is_valid: false,
            schema_type: 'ActionSchema',
            message: `Lỗi cú pháp YAML: ${e.message}`,
            errors: [e.message],
            warnings: [],
          });
          setIsValidating(false);
          return;
        }
        const res = await compilerApi.validateAction(code);
        setValidationResult(res);
      } else if (mode === 'blueprint') {
        try {
          yaml.load(code);
        } catch (e: any) {
          setValidationResult({
            is_valid: false,
            schema_type: 'BlueprintSchema',
            message: `Lỗi cú pháp YAML: ${e.message}`,
            errors: [e.message],
            warnings: [],
          });
          setIsValidating(false);
          return;
        }
        const res = await compilerApi.validateBlueprint(code, extractedId || undefined);
        setValidationResult(res);
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi gọi API validate.');
    } finally {
      setIsValidating(false);
    }
  };

  // Create PR and push changes
  const handleCreatePullRequest = async () => {
    // 1. Tự động trích xuất ID nếu extractedId rỗng
    let currentId = extractedId.trim();
    if (!currentId) {
      try {
        if (mode === 'step') {
          const obj = JSON.parse(code);
          currentId = (obj.step_id || obj.id || '').trim().replace(/^[\/\\]+/, '');
        } else if (mode === 'blueprint') {
          const obj = yaml.load(code) as any;
          if (obj && typeof obj === 'object') {
            currentId = (obj.blueprint_id || obj.id || '').trim().replace(/^[\/\\]+/, '');
          }
        } else {
          const obj = yaml.load(code) as any;
          if (obj && typeof obj === 'object') {
            currentId = (obj.action_id || obj.id || '').trim().replace(/^[\/\\]+/, '');
          }
        }
      } catch {
        // syntax error handled below
      }
    }

    // Kiểm tra chặn: Nếu là sửa file kịch bản cũ mà ID bị cố tình thay đổi, từ chối tạo PR ngay lập tức!
    if (isLockedFile && filePath) {
      const expectedId = filePath.replace(/\.(yaml|yml)$/, '');
      if (currentId !== expectedId) {
        setErrorMessage(
          `LỖI TỪ CHỐI TẠO PR: ID kịch bản trong mã nguồn ("${currentId || 'Trống'}") không khớp với ID bất biến ("${expectedId}"). Bạn không được phép thay đổi ID của kịch bản đã tồn tại vì sẽ làm hỏng các kịch bản khác đang phụ thuộc!`
        );
        return;
      }
    }

    // Chặn tạo PR nếu chưa sửa đổi code khi sửa file kịch bản đã tồn tại
    const hasCodeChanges = !isLockedFile ? code.trim().length > 0 : code.trim() !== initialCode.trim();
    if (isLockedFile && !hasCodeChanges) {
      setErrorMessage('Không có thay đổi nào trong mã nguồn để tạo commit hoặc Pull Request.');
      return;
    }

    // Gắn comment # Version: ... ở đầu file nếu người dùng có nhập version (không đụng vào nội dung code hoặc ID)
    let finalCode = code;
    if (versionInput) {
      finalCode = applyVersionHeaderToYaml(code, versionInput);
    }

    if (!currentId) {
      setErrorMessage(`Vui lòng đảm bảo mã YAML có chứa '${mode === 'action' ? 'action_id' : 'blueprint_id'}' hợp lệ.`);
      return;
    }

    // Tự động gán PR title nếu người dùng chưa điền
    const baseName = currentId.split('/').pop() || currentId;
    const finalPrTitle = prTitle.trim() || `Update ${mode} ${baseName}`;

    setIsCreatingPR(true);
    setErrorMessage(null);
    setCreatedPR(null);

    try {
      let parsedPayload: any = code;
      if (mode === 'step') {
        try {
          parsedPayload = JSON.parse(code);
        } catch (e: any) {
          setErrorMessage(`JSON không hợp lệ: ${e.message}`);
          setIsCreatingPR(false);
          return;
        }
      }

      // 1. Validate first before PR
      let val: ValidationResult;
      if (mode === 'step') {
        val = await compilerApi.validateStep(parsedPayload);
      } else if (mode === 'action') {
        val = await compilerApi.validateAction(code);
      } else {
        val = await compilerApi.validateBlueprint(code, currentId || undefined);
      }

      if (!val.is_valid) {
        setValidationResult(val);
        setErrorMessage(`Dữ liệu ${mode.toUpperCase()} chưa đúng chuẩn Schema, vui lòng sửa các lỗi bên dưới.`);
        setIsCreatingPR(false);
        return;
      }

      // 2. Create Pull Request - luôn gửi chuỗi finalCode đã chuẩn hóa
      const pr = await gitopsApi.createPR({
        title: finalPrTitle,
        description: prDescription.trim() || `Tạo từ Artifact Studio cho ${mode} ${baseName}`,
        author: authorName.trim() || 'Developer',
        role: authorRole.trim() || 'developer',
        branch_name: customBranchName.trim() || undefined,
        files: [
          {
            extension: '.yaml',
            content: finalCode,
            change_type: isLockedFile ? 'modify' : 'add',
          },
        ],
      });

      setCreatedPR(pr);
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi tạo Pull Request.');
    } finally {
      setIsCreatingPR(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', height: '100%' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '4px' }}>
            <h1 className="page-title" style={{ margin: 0, fontSize: '1.5rem', fontWeight: 800 }}>
              {fixedMode === 'action'
                ? 'Action Studio'
                : fixedMode === 'blueprint'
                ? 'Blueprint Studio'
                : mode === 'blueprint'
                ? 'Blueprint Studio'
                : 'Action Studio'}
            </h1>
            <span style={{
              fontSize: '0.65rem',
              fontWeight: 800,
              padding: '3px 8px',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              borderRadius: '6px',
              background: mode === 'blueprint' ? 'rgba(56, 189, 248, 0.15)' : 'rgba(99, 102, 241, 0.15)',
              color: mode === 'blueprint' ? '#38bdf8' : '#818cf8',
              border: `1px solid ${mode === 'blueprint' ? 'rgba(56, 189, 248, 0.3)' : 'rgba(99, 102, 241, 0.3)'}`
            }}>
              {mode === 'blueprint' ? 'Macro Process Orchestration' : 'Semantic Symbol Resolution'}
            </span>
            {isCacheHit && (
              <span style={{
                fontSize: '0.7rem',
                padding: '3px 8px',
                borderRadius: '6px',
                background: 'rgba(16, 185, 129, 0.12)',
                color: '#34d399',
                border: '1px solid rgba(16, 185, 129, 0.25)',
                display: 'flex',
                alignItems: 'center',
                gap: '4px'
              }}>
                <Database size={11} />
                <span>Cache Hit (0ms)</span>
              </span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'nowrap' }}>
          <button
            onClick={() => navigate(mode === 'blueprint' ? '/scenarios/blueprints' : '/scenarios/actions')}
            className="btn btn-secondary"
            style={{ padding: '8px 14px', fontSize: '0.85rem' }}
            title="Quay lại danh sách kịch bản"
          >
            <ArrowLeft size={16} />
            <span>{mode === 'blueprint' ? 'Quay lại Blueprints' : 'Quay lại Actions'}</span>
          </button>

          <div style={{ display: 'flex', gap: '8px' }}>
            {/* Mode Switcher */}
            {fixedMode ? (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '6px 14px',
                  background: fixedMode === 'blueprint' ? 'rgba(56, 189, 248, 0.12)' : 'rgba(99, 102, 241, 0.12)',
                  borderRadius: 'var(--radius-md)',
                  border: `1px solid ${fixedMode === 'blueprint' ? 'rgba(56, 189, 248, 0.3)' : 'rgba(99, 102, 241, 0.3)'}`,
                  color: fixedMode === 'blueprint' ? '#38bdf8' : '#a5b4fc',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                }}
              >
                {fixedMode === 'blueprint' ? <FileText size={14} color="#38bdf8" /> : <Layers size={14} color="#818cf8" />}
                <span>{fixedMode === 'blueprint' ? 'Blueprint Studio' : 'Action Studio'}</span>
              </div>
            ) : isLockedFile ? (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '6px 14px',
                  background: 'rgba(99, 102, 241, 0.15)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid rgba(99, 102, 241, 0.35)',
                  color: '#a5b4fc',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                }}
                title="Đang trong chế độ chỉnh sửa file kịch bản, không thể chuyển đổi loại kịch bản"
              >
                <Lock size={14} color="#818cf8" />
                <span>{mode === 'blueprint' ? 'Chế độ Blueprint' : 'Chế độ Action'} (Khóa)</span>
              </div>
            ) : (
              <div style={{
                display: 'flex',
                background: 'rgba(255, 255, 255, 0.05)',
                padding: '4px',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)'
              }}>
                <button
                  onClick={() => handleModeSwitch('action')}
                  className={`btn ${mode === 'action' ? 'btn-primary' : 'btn-ghost'}`}
                  style={{ padding: '8px 12px', fontSize: '0.875rem' }}
                  title="Action Studio"
                >
                  <Layers size={16} />
                  <span className="hide-on-mobile">Action</span>
                </button>
                <button
                  onClick={() => handleModeSwitch('blueprint')}
                  className={`btn ${mode === 'blueprint' ? 'btn-primary' : 'btn-ghost'}`}
                  style={{ padding: '8px 12px', fontSize: '0.875rem' }}
                  title="Blueprint Studio"
                >
                  <FileText size={16} />
                  <span className="hide-on-mobile">Blueprint</span>
                </button>
              </div>
            )}

            {/* View Mode Toggle */}
            <div style={{
              display: 'flex',
              background: 'rgba(255, 255, 255, 0.05)',
              padding: '4px',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-subtle)'
            }}>
              <button
                onClick={() => setViewMode('code')}
                className={`btn ${viewMode === 'code' ? 'btn-primary' : 'btn-ghost'}`}
                style={{ padding: '8px 12px', fontSize: '0.875rem' }}
                title="Chỉ hiện Code"
              >
                <Code2 size={16} />
              </button>
              <button
                onClick={() => setViewMode('split')}
                className={`btn ${viewMode === 'split' ? 'btn-primary' : 'btn-ghost'}`}
                style={{ padding: '8px 12px', fontSize: '0.875rem' }}
                title="Chia đôi màn hình"
              >
                <Columns size={16} />
              </button>
              <button
                onClick={() => setViewMode('flow')}
                className={`btn ${viewMode === 'flow' ? 'btn-primary' : 'btn-ghost'}`}
                style={{ padding: '8px 12px', fontSize: '0.875rem' }}
                title="Chỉ hiện Sơ đồ"
              >
                <Monitor size={16} />
              </button>
            </div>
          </div>
          
          <button
            onClick={() => loadBackendSchema(mode, true)}
            className="btn btn-secondary"
            style={{ padding: '8px 16px', fontSize: '0.875rem', borderColor: 'var(--accent-cyan)' }}
            disabled={isLoadingBackend}
            title="Nhấn để tải lại Symbols và Schema mới nhất từ backend sau khi PR được merge"
          >
            <RefreshCw size={16} className={isLoadingBackend ? 'spin' : ''} />
            <span>Đồng bộ Cache</span>
          </button>
        </div>
      </div>

      {/* BOTTOM: Split IDE and Visualizer */}
      <div style={{ display: 'grid', gridTemplateColumns: viewMode === 'split' ? '1fr 1fr' : '1fr', gap: '20px', flex: 1, minHeight: '600px' }}>
        
        {/* LEFT: Editor */}
        {viewMode !== 'flow' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', height: '100%', minWidth: 0, gridColumn: viewMode === 'code' ? '1 / -1' : undefined }}>

          {/* Fixed Metadata Header Card */}
          <div className="card" style={{
            padding: '14px 18px',
            background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.85) 0%, rgba(15, 23, 42, 0.95) 100%)',
            border: '1px solid #334155',
            borderRadius: '10px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
          }}>
            {/* Top Row: ID Kịch Bản (Cố định) & Version Field */}
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px', flexWrap: 'wrap' }}>
              {/* ID Kịch Bản */}
              <div style={{ flex: 1, minWidth: '220px' }}>
                <label style={{ fontSize: '0.72rem', fontWeight: 700, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: '5px', marginBottom: '4px' }}>
                  <Lock size={12} color="#f59e0b" />
                  <span>ID KỊCH BẢN (CỐ ĐỊNH)</span>
                </label>
                <div style={{
                  padding: '7px 12px',
                  background: 'rgba(15, 23, 42, 0.9)',
                  border: '1px solid #475569',
                  borderRadius: '6px',
                  fontFamily: 'monospace',
                  fontSize: '0.82rem',
                  color: '#38bdf8',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '8px',
                }}>
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {extractedId || (isLockedFile ? filePath.replace(/\.(yaml|yml)$/, '') : 'Tự động sinh theo ID...')}
                  </span>
                  <span style={{ fontSize: '0.65rem', padding: '1px 6px', background: 'rgba(245, 158, 11, 0.15)', color: '#fbbf24', borderRadius: '4px', fontWeight: 600, flexShrink: 0 }}>
                    ReadOnly
                  </span>
                </div>
              </div>

              {/* Version Form Field */}
              <div style={{ width: '150px', flexShrink: 0 }}>
                <label style={{ fontSize: '0.72rem', fontWeight: 700, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: '5px', marginBottom: '4px' }}>
                  <Tag size={12} color="#10b981" />
                  <span>VERSION</span>
                </label>
                <input
                  type="text"
                  className="form-control"
                  value={versionInput}
                  onChange={(e) => handleVersionChange(e.target.value)}
                  placeholder="1.0.0"
                  style={{
                    padding: '6px 10px',
                    fontSize: '0.82rem',
                    fontFamily: 'monospace',
                    borderColor: '#334155',
                    background: '#0f172a',
                    color: '#34d399',
                    fontWeight: 600,
                    width: '100%',
                  }}
                />
              </div>
            </div>

            {/* Bottom Row: GitOps File Path (Full Width, never squashed or wrapped awkwardly) */}
            <div>
              <label style={{ fontSize: '0.72rem', fontWeight: 700, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: '5px', marginBottom: '4px' }}>
                <FileCode size={12} color="#818cf8" />
                <span>ĐƯỜNG DẪN FILE GITOPS</span>
              </label>
              <div style={{
                padding: '7px 12px',
                background: 'rgba(15, 23, 42, 0.7)',
                border: '1px solid #334155',
                borderRadius: '6px',
                fontFamily: 'monospace',
                fontSize: '0.82rem',
                color: '#cbd5e1',
                wordBreak: 'break-all',
              }} title={filePath}>
                {filePath || 'Chưa xác định'}
              </div>
            </div>
          </div>

          {/* Blueprint Metadata & Execution Governance Form */}
          {mode === 'blueprint' && (
            <div className="card" style={{
              padding: '14px 18px',
              background: 'linear-gradient(135deg, rgba(24, 32, 50, 0.95) 0%, rgba(15, 23, 42, 0.98) 100%)',
              border: '1px solid #334155',
              borderRadius: '10px',
              boxShadow: '0 4px 16px rgba(0, 0, 0, 0.3)',
            }}>
              {/* Form Header with Title, Summary Pills & Collapse Toggle */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '12px',
                  flexWrap: 'wrap',
                  paddingBottom: isBpFormExpanded ? '12px' : '0',
                  borderBottom: isBpFormExpanded ? '1px solid rgba(255, 255, 255, 0.07)' : 'none',
                  cursor: 'pointer',
                }}
                onClick={() => setIsBpFormExpanded(!isBpFormExpanded)}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <div style={{
                    width: '26px',
                    height: '26px',
                    borderRadius: '6px',
                    background: 'rgba(99, 102, 241, 0.2)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: '#818cf8',
                  }}>
                    <Settings2 size={15} />
                  </div>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ fontSize: '0.88rem', fontWeight: 700, color: '#f8fafc' }}>
                        Cấu hình Quản trị & Thực thi Blueprint
                      </span>
                      <span style={{
                        fontSize: '0.68rem',
                        padding: '1px 6px',
                        borderRadius: '4px',
                        background: 'rgba(99, 102, 241, 0.15)',
                        color: '#a5b4fc',
                        fontWeight: 600,
                      }}>
                        Form Metadata
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.74rem', color: '#94a3b8' }}>
                      Điền thông tin quản lý quy trình (phòng ban, mức nhạy cảm, timeout, retry, fallback) tự động đồng bộ mã YAML.
                    </p>
                  </div>
                </div>

                {/* Summary Pills */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: 'rgba(255, 255, 255, 0.06)',
                    color: '#cbd5e1',
                    fontFamily: 'monospace',
                  }}>
                    {bpMetadata.department || 'GENERAL'}
                  </span>

                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    fontWeight: 600,
                    background: bpMetadata.sensitivity_level === 'CRITICAL' ? 'rgba(244, 63, 94, 0.18)' :
                                bpMetadata.sensitivity_level === 'HIGH' ? 'rgba(249, 115, 22, 0.18)' :
                                bpMetadata.sensitivity_level === 'MEDIUM' ? 'rgba(245, 158, 11, 0.18)' :
                                'rgba(16, 185, 129, 0.18)',
                    color: bpMetadata.sensitivity_level === 'CRITICAL' ? '#fb7185' :
                           bpMetadata.sensitivity_level === 'HIGH' ? '#fb923c' :
                           bpMetadata.sensitivity_level === 'MEDIUM' ? '#fbbf24' :
                           '#34d399',
                    border: `1px solid ${
                      bpMetadata.sensitivity_level === 'CRITICAL' ? 'rgba(244, 63, 94, 0.35)' :
                      bpMetadata.sensitivity_level === 'HIGH' ? 'rgba(249, 115, 22, 0.35)' :
                      bpMetadata.sensitivity_level === 'MEDIUM' ? 'rgba(245, 158, 11, 0.35)' :
                      'rgba(16, 185, 129, 0.35)'
                    }`,
                  }}>
                    {bpMetadata.sensitivity_level}
                  </span>

                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: 'rgba(255, 255, 255, 0.06)',
                    color: '#94a3b8',
                  }}>
                    {Math.round(bpMetadata.global_timeout_ms / 1000)}s • {bpMetadata.max_retries} retry
                  </span>

                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: bpMetadata.headless ? 'rgba(56, 189, 248, 0.12)' : 'rgba(245, 158, 11, 0.12)',
                    color: bpMetadata.headless ? '#38bdf8' : '#fbbf24',
                  }}>
                    {bpMetadata.headless ? 'Headless' : 'UI Mode'}
                  </span>

                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: 'rgba(255, 255, 255, 0.06)',
                    color: '#cbd5e1',
                  }}>
                    {bpMetadata.viewport_width}×{bpMetadata.viewport_height}
                  </span>

                  <span style={{
                    fontSize: '0.72rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: bpMetadata.record_trace === 'none' ? 'rgba(100, 116, 139, 0.2)' : 'rgba(16, 185, 129, 0.12)',
                    color: bpMetadata.record_trace === 'none' ? '#94a3b8' : '#34d399',
                  }}>
                    Trace: {bpMetadata.record_trace}
                  </span>


                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setIsBpFormExpanded(!isBpFormExpanded);
                    }}
                    style={{
                      background: 'none',
                      border: 'none',
                      color: '#94a3b8',
                      cursor: 'pointer',
                      padding: '4px',
                      display: 'flex',
                      alignItems: 'center',
                    }}
                  >
                    {isBpFormExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                  </button>
                </div>
              </div>

              {/* Expanded Form Grid */}
              {isBpFormExpanded && (
                <div style={{ marginTop: '14px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {/* Row 1: Description */}
                  <div>
                    <label style={{ fontSize: '0.75rem', fontWeight: 600, color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                      Mô tả quy trình tổng thể (description)
                    </label>
                    <input
                      type="text"
                      className="form-control"
                      value={bpMetadata.description}
                      onChange={(e) => handleBpMetaFieldChange('description', e.target.value)}
                      placeholder="VD: Quy trình tổng thể đặt bánh pizza tự động và xác nhận banner..."
                      style={{ fontSize: '0.82rem' }}
                    />
                  </div>

                  {/* Row 2: 3 Groups */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '14px' }}>
                    {/* Col 1: Phân loại */}
                    <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '12px', borderRadius: '8px', border: '1px solid #1e293b' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '8px', color: '#818cf8', fontSize: '0.78rem', fontWeight: 700 }}>
                        <Shield size={13} />
                        <span>Phân Loại & Quản Trị</span>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                            Phòng ban (Department)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={bpMetadata.department}
                            onChange={(e) => handleBpMetaFieldChange('department', e.target.value)}
                            placeholder="GENERAL, FINANCE, HR..."
                            style={{ fontSize: '0.8rem' }}
                          />
                        </div>

                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                            Mức độ nhạy cảm (Sensitivity)
                          </label>
                          <select
                            className="form-control"
                            value={bpMetadata.sensitivity_level}
                            onChange={(e) => handleBpMetaFieldChange('sensitivity_level', e.target.value as any)}
                            style={{ fontSize: '0.8rem' }}
                          >
                            <option value="LOW">LOW — Mức độ thấp (An toàn)</option>
                            <option value="MEDIUM">MEDIUM — Mức độ trung bình</option>
                            <option value="HIGH">HIGH — Mức độ cao</option>
                            <option value="CRITICAL">CRITICAL — Tối quan trọng</option>
                          </select>
                        </div>

                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                            Tags tuân thủ (Compliance)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={bpMetadata.compliance_tags_str}
                            onChange={(e) => handleBpMetaFieldChange('compliance_tags_str', e.target.value)}
                            placeholder="VD: GDPR, PCI-DSS, SOX"
                            style={{ fontSize: '0.8rem' }}
                          />
                        </div>
                      </div>
                    </div>

                    {/* Col 2: Thực thi Playwright */}
                    <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '12px', borderRadius: '8px', border: '1px solid #1e293b' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '8px', color: '#38bdf8', fontSize: '0.78rem', fontWeight: 700 }}>
                        <Activity size={13} />
                        <span>Thực Thi & Trình Duyệt</span>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '8px' }}>
                          <div>
                            <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                              Timeout (ms)
                            </label>
                            <input
                              type="number"
                              className="form-control"
                              value={bpMetadata.global_timeout_ms}
                              onChange={(e) => handleBpMetaFieldChange('global_timeout_ms', Number(e.target.value) || 30000)}
                              step="5000"
                              min="5000"
                              style={{ fontSize: '0.8rem', fontFamily: 'monospace' }}
                            />
                          </div>

                          <div>
                            <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                              Thử lại (Retries)
                            </label>
                            <select
                              className="form-control"
                              value={bpMetadata.max_retries}
                              onChange={(e) => handleBpMetaFieldChange('max_retries', Number(e.target.value))}
                              style={{ fontSize: '0.8rem' }}
                            >
                              <option value={0}>0 lần</option>
                              <option value={1}>1 lần</option>
                              <option value={2}>2 lần</option>
                              <option value={3}>3 lần</option>
                              <option value={4}>4 lần</option>
                              <option value={5}>5 lần</option>
                            </select>
                          </div>
                        </div>

                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                            Chụp ảnh tự động khi chạy (screenshot_level)
                          </label>
                          <select
                            className="form-control"
                            value={bpMetadata.screenshot_level}
                            onChange={(e) => handleBpMetaFieldChange('screenshot_level', e.target.value as any)}
                            style={{ fontSize: '0.78rem' }}
                          >
                            <option value="on_fail">on_fail (Chỉ chụp khi Action thất bại)</option>
                            <option value="on_action_end">on_action_end (Chụp ở cuối mỗi Action)</option>
                            <option value="none">none (Không chụp ảnh)</option>
                          </select>
                        </div>
                      </div>
                    </div>

                    {/* Col 3: Circuit Breaker Fallback */}
                    <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '12px', borderRadius: '8px', border: '1px solid #1e293b' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '8px', color: '#f59e0b', fontSize: '0.78rem', fontWeight: 700 }}>
                        <RotateCcw size={13} />
                        <span>Dự Phòng Sự Cố (Circuit Breaker)</span>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '2px' }}>
                            Fallback Blueprint (Kịch bản dự phòng khi sập)
                          </label>
                          <select
                            className="form-control"
                            value={bpMetadata.fallback_blueprint_id}
                            onChange={(e) => handleBpMetaFieldChange('fallback_blueprint_id', e.target.value)}
                            style={{ fontSize: '0.78rem', fontFamily: 'monospace' }}
                          >
                            <option value="">(Không chọn — dừng quy trình khi lỗi)</option>
                            {existingBlueprints
                              .filter((id) => id !== extractedId)
                              .map((id) => (
                                <option key={id} value={id}>
                                  {id}
                                </option>
                              ))}
                          </select>
                          <p style={{ margin: '3px 0 0', fontSize: '0.7rem', color: '#64748b' }}>
                            Tự động kích hoạt khi quy trình chính gặp lỗi hệ thống hoặc vỡ Circuit Breaker.
                          </p>
                        </div>

                        {bpMetadata.fallback_blueprint_id && (
                          <div style={{
                            padding: '6px 10px',
                            borderRadius: '6px',
                            background: 'rgba(245, 158, 11, 0.1)',
                            border: '1px solid rgba(245, 158, 11, 0.25)',
                            fontSize: '0.72rem',
                            color: '#fbbf24',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                          }}>
                            <span>Đang dùng fallback: <strong>{bpMetadata.fallback_blueprint_id.split('/').pop()}</strong></span>
                            <button
                              type="button"
                              onClick={() => handleBpMetaFieldChange('fallback_blueprint_id', '')}
                              style={{
                                background: 'none',
                                border: 'none',
                                color: '#f87171',
                                cursor: 'pointer',
                                fontSize: '0.72rem',
                                fontWeight: 600,
                              }}
                            >
                              Gỡ bỏ
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Row 3: Cấu hình Trình duyệt & Ngữ cảnh Playwright (browser_config) */}
                  <div style={{
                    background: 'linear-gradient(180deg, rgba(30, 41, 59, 0.4) 0%, rgba(15, 23, 42, 0.6) 100%)',
                    padding: '14px',
                    borderRadius: '8px',
                    border: '1px solid rgba(56, 189, 248, 0.2)',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#38bdf8', fontSize: '0.82rem', fontWeight: 700 }}>
                        <Monitor size={15} />
                        <span>Cấu Hình Trình Duyệt & Ngữ Cảnh Playwright (browser_config)</span>
                      </div>
                      <span style={{ fontSize: '0.72rem', color: '#64748b' }}>
                        Áp dụng tự động cho toàn bộ Action/Step trong quy trình Blueprint
                      </span>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '14px' }}>
                      {/* Col 1: Chế độ hiển thị & Ghi Trace */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                            Chế độ hiển thị trình duyệt (headless)
                          </label>
                          <div style={{ display: 'flex', gap: '6px' }}>
                            <button
                              type="button"
                              onClick={() => handleBpMetaFieldChange('headless', true)}
                              style={{
                                flex: 1,
                                padding: '6px 10px',
                                borderRadius: '6px',
                                fontSize: '0.76rem',
                                fontWeight: 600,
                                cursor: 'pointer',
                                border: bpMetadata.headless ? '1px solid #38bdf8' : '1px solid #334155',
                                background: bpMetadata.headless ? 'rgba(56, 189, 248, 0.15)' : 'rgba(15, 23, 42, 0.6)',
                                color: bpMetadata.headless ? '#38bdf8' : '#94a3b8',
                              }}
                            >
                              Headless (Chạy ngầm - Tối ưu)
                            </button>
                            <button
                              type="button"
                              onClick={() => handleBpMetaFieldChange('headless', false)}
                              style={{
                                flex: 1,
                                padding: '6px 10px',
                                borderRadius: '6px',
                                fontSize: '0.76rem',
                                fontWeight: 600,
                                cursor: 'pointer',
                                border: !bpMetadata.headless ? '1px solid #f59e0b' : '1px solid #334155',
                                background: !bpMetadata.headless ? 'rgba(245, 158, 11, 0.15)' : 'rgba(15, 23, 42, 0.6)',
                                color: !bpMetadata.headless ? '#fbbf24' : '#94a3b8',
                              }}
                            >
                              UI (Hiện Browser)
                            </button>
                          </div>
                        </div>

                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                            Ghi lại Trace DOM/Network (record_trace)
                          </label>
                          <select
                            className="form-control"
                            value={bpMetadata.record_trace}
                            onChange={(e) => handleBpMetaFieldChange('record_trace', e.target.value as any)}
                            style={{ fontSize: '0.78rem' }}
                          >
                            <option value="retain-on-failure">retain-on-failure (Chỉ lưu ZIP khi Action thất bại - Khuyến nghị)</option>
                            <option value="always">always (Luôn ghi & lưu file ZIP mọi lần chạy)</option>
                            <option value="none">none (Không ghi trace - Tối đa hiệu năng)</option>
                          </select>
                        </div>
                      </div>

                      {/* Col 2: Kích thước màn hình (Viewport) */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                            Độ phân giải màn hình Viewport (Width × Height)
                          </label>
                          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                            <div style={{ flex: 1 }}>
                              <input
                                type="number"
                                className="form-control"
                                value={bpMetadata.viewport_width}
                                onChange={(e) => handleBpMetaFieldChange('viewport_width', Number(e.target.value) || 1920)}
                                placeholder="1920"
                                style={{ fontSize: '0.8rem' }}
                              />
                            </div>
                            <span style={{ color: '#64748b', fontSize: '0.8rem' }}>×</span>
                            <div style={{ flex: 1 }}>
                              <input
                                type="number"
                                className="form-control"
                                value={bpMetadata.viewport_height}
                                onChange={(e) => handleBpMetaFieldChange('viewport_height', Number(e.target.value) || 1080)}
                                placeholder="1080"
                                style={{ fontSize: '0.8rem' }}
                              />
                            </div>
                          </div>
                        </div>

                        {/* Presets */}
                        <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', marginTop: '2px' }}>
                          <button
                            type="button"
                            onClick={() => {
                              handleBpMetaFieldChange('viewport_width', 1920);
                              handleBpMetaFieldChange('viewport_height', 1080);
                            }}
                            style={{
                              padding: '2px 6px',
                              borderRadius: '4px',
                              fontSize: '0.7rem',
                              border: bpMetadata.viewport_width === 1920 && bpMetadata.viewport_height === 1080 ? '1px solid #38bdf8' : '1px solid #334155',
                              background: bpMetadata.viewport_width === 1920 && bpMetadata.viewport_height === 1080 ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                              color: '#cbd5e1',
                              cursor: 'pointer',
                            }}
                          >
                            1920×1080 (FHD)
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              handleBpMetaFieldChange('viewport_width', 1366);
                              handleBpMetaFieldChange('viewport_height', 768);
                            }}
                            style={{
                              padding: '2px 6px',
                              borderRadius: '4px',
                              fontSize: '0.7rem',
                              border: bpMetadata.viewport_width === 1366 && bpMetadata.viewport_height === 768 ? '1px solid #38bdf8' : '1px solid #334155',
                              background: bpMetadata.viewport_width === 1366 && bpMetadata.viewport_height === 768 ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                              color: '#cbd5e1',
                              cursor: 'pointer',
                            }}
                          >
                            1366×768 (HD)
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              handleBpMetaFieldChange('viewport_width', 1280);
                              handleBpMetaFieldChange('viewport_height', 720);
                            }}
                            style={{
                              padding: '2px 6px',
                              borderRadius: '4px',
                              fontSize: '0.7rem',
                              border: bpMetadata.viewport_width === 1280 && bpMetadata.viewport_height === 720 ? '1px solid #38bdf8' : '1px solid #334155',
                              background: bpMetadata.viewport_width === 1280 && bpMetadata.viewport_height === 720 ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
                              color: '#cbd5e1',
                              cursor: 'pointer',
                            }}
                          >
                            1280×720
                          </button>
                        </div>
                      </div>

                      {/* Col 3: Múi giờ & User Agent */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                            Múi giờ trình duyệt (timezone_id)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={bpMetadata.timezone_id}
                            onChange={(e) => handleBpMetaFieldChange('timezone_id', e.target.value)}
                            placeholder="Asia/Ho_Chi_Minh"
                            style={{ fontSize: '0.8rem' }}
                          />
                        </div>

                        <div>
                          <label style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '4px' }}>
                            Tùy chỉnh User-Agent (user_agent)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={bpMetadata.user_agent}
                            onChange={(e) => handleBpMetaFieldChange('user_agent', e.target.value)}
                            placeholder="Mặc định của Playwright Chromium"
                            style={{ fontSize: '0.8rem' }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Monaco Code Editor */}
          <div className="card" style={{ padding: '0', overflow: 'hidden', border: '1px solid var(--border-subtle)' }}>
            <div style={{
              padding: '10px 16px',
              background: 'rgba(255, 255, 255, 0.03)',
              borderBottom: '1px solid var(--border-subtle)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <FileCode size={16} color="#818cf8" />
                <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                  {mode === 'step' ? 'JSON Step Definition' : `${mode.toUpperCase()} YAML Definition`}
                </span>
                {extractedId && (
                  <span style={{
                    fontSize: '0.75rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    background: 'rgba(99, 102, 241, 0.1)',
                    color: '#a5b4fc',
                    fontFamily: 'monospace'
                  }}>
                    ID: {extractedId}
                  </span>
                )}
                {isLockedFile && (
                  <span style={{
                    fontSize: '0.7rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    fontWeight: 600,
                    background: code.trim() !== initialCode.trim() ? 'rgba(245, 158, 11, 0.15)' : 'rgba(100, 116, 139, 0.15)',
                    color: code.trim() !== initialCode.trim() ? '#fbbf24' : '#94a3b8',
                    border: `1px solid ${code.trim() !== initialCode.trim() ? 'rgba(245, 158, 11, 0.3)' : 'rgba(100, 116, 139, 0.3)'}`
                  }}>
                    {code.trim() !== initialCode.trim() ? '● Đã sửa đổi' : 'Chưa thay đổi'}
                  </span>
                )}
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                <span>Định dạng: <strong style={{ color: '#818cf8' }}>{mode === 'step' ? 'JSON' : 'YAML'}</strong></span>
                <span>•</span>
                <span>Gợi ý Symbols: <strong>Ctrl + Space</strong></span>
              </div>
            </div>

            <div style={{ height: '520px' }}>
              <Editor
                height="100%"
                language={mode === 'step' ? 'json' : 'yaml'}
                theme="vs-dark"
                value={code}
                onChange={handleEditorChange}
                onMount={handleEditorDidMount}
                options={{
                  automaticLayout: true,
                  minimap: { enabled: false },
                  fontSize: 13,
                  lineHeight: 20,
                  letterSpacing: 0,
                  fontLigatures: false,
                  fontWeight: '400',
                  fontFamily: "'JetBrains Mono', Consolas, 'Courier New', monospace",
                  formatOnPaste: false,
                  formatOnType: false,
                  scrollBeyondLastLine: false,
                  wordWrap: 'on',
                  tabSize: 2,
                  trimAutoWhitespace: false,
                  quickSuggestions: { other: true, comments: false, strings: true },
                  suggestOnTriggerCharacters: true,
                  acceptSuggestionOnCommitCharacter: false,
                  tabCompletion: 'on',
                  acceptSuggestionOnEnter: 'smart',
                }}
              />
            </div>
          </div>

          {/* Validation Result Box */}
          {validationResult && (
            <div
              className="card"
              style={{
                padding: '16px',
                borderLeft: `4px solid ${validationResult.is_valid ? 'var(--color-success)' : 'var(--color-danger)'}`,
                background: validationResult.is_valid ? 'rgba(16, 185, 129, 0.05)' : 'rgba(239, 68, 68, 0.05)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                {validationResult.is_valid ? (
                  <CheckCircle2 size={20} color="var(--color-success)" />
                ) : (
                  <AlertTriangle size={20} color="var(--color-danger)" />
                )}
                <div>
                  <h4 style={{ fontSize: '0.95rem', fontWeight: 600 }}>
                    {validationResult.is_valid
                      ? `Chuẩn ${validationResult.schema_type} Hợp Lệ!`
                      : `Phát hiện lỗi Schema trong ${validationResult.schema_type}`}
                  </h4>
                  <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                    {validationResult.message}
                  </p>
                </div>
              </div>

              {validationResult.errors && validationResult.errors.length > 0 && (
                <div style={{ marginTop: '12px', padding: '10px', background: 'rgba(0,0,0,0.3)', borderRadius: '6px' }}>
                  <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--color-danger)' }}>Chi tiết lỗi:</span>
                  <ul style={{ margin: '6px 0 0 16px', fontSize: '0.8rem', color: '#fca5a5' }}>
                    {validationResult.errors.map((err, idx) => (
                      <li key={idx}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* PR Error Message */}
          {errorMessage && (
            <div style={{
              padding: '12px',
              background: 'rgba(239, 68, 68, 0.1)',
              border: '1px solid rgba(239, 68, 68, 0.3)',
              borderRadius: '8px',
              color: '#fca5a5',
              fontSize: '0.85rem',
              marginBottom: '14px'
            }}>
              {errorMessage}
            </div>
          )}

          {/* Success PR Created */}
          {createdPR && (
            <div style={{
              padding: '14px',
              background: 'rgba(16, 185, 129, 0.1)',
              border: '1px solid rgba(16, 185, 129, 0.3)',
              borderRadius: '8px',
              marginBottom: '16px'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#34d399', fontWeight: 600, fontSize: '0.9rem' }}>
                <CheckCircle2 size={18} />
                <span>Pull Request #{createdPR.id} đã được tạo thành công!</span>
              </div>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
                Nhánh tạm: <code style={{ color: '#818cf8' }}>{createdPR.source_branch}</code>
              </p>
              <div style={{ marginTop: '12px' }}>
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: '0.8rem', width: '100%', justifyContent: 'center' }}
                  onClick={() => navigate(`/gitops/prs/${createdPR.id}`)}
                >
                  <span>Mở Review & Diff PR #{createdPR.id}</span>
                  <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}

          {/* GitOps PR Form */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', marginBottom: '16px' }}>
            
            {/* File Path display (Auto derived from ID) */}
            <div>
              <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Đường dẫn file (Tự động sinh từ ID)</span>
                <span style={{ fontSize: '0.75rem', color: '#10b981' }}>Khóa</span>
              </label>
              <div
                style={{
                  padding: '8px 12px',
                  background: 'rgba(255, 255, 255, 0.03)',
                  border: '1px dashed var(--border-subtle)',
                  borderRadius: '6px',
                  fontFamily: 'monospace',
                  fontSize: '0.85rem',
                  color: filePath ? 'var(--text-primary)' : 'var(--text-muted)'
                }}
              >
                {filePath || 'Vui lòng điền ID vào nội dung YAML...'}
              </div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '4px', display: 'block' }}>
                💡 File phải có định dạng <code>.yaml</code> và tên trùng với <code>{mode}_id</code>.
              </span>
            </div>

            {/* PR Title */}
            <div>
              <label className="form-label">Tiêu đề Pull Request *</label>
              <input
                type="text"
                className="form-control"
                value={prTitle}
                onChange={(e) => setPrTitle(e.target.value)}
                placeholder={`Thêm ${mode} mới...`}
              />
            </div>

            {/* Auto Feature Branch */}
            <div>
              <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Tên Feature Branch tạm</span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Tự sinh & tự xóa sau merge</span>
              </label>
              <div style={{ position: 'relative' }}>
                <input
                  type="text"
                  className="form-control"
                  value={customBranchName}
                  onChange={(e) => setCustomBranchName(e.target.value)}
                  placeholder="feature/auto_generated_name"
                  style={{ fontFamily: 'monospace', fontSize: '0.85rem', paddingLeft: '32px' }}
                />
                <GitBranch size={14} style={{ position: 'absolute', left: '10px', top: '12px', color: 'var(--text-muted)' }} />
              </div>
            </div>

            {/* Author & Role */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
              <div>
                <label className="form-label">Tác giả</label>
                <input
                  type="text"
                  className="form-control"
                  value={authorName}
                  onChange={(e) => setAuthorName(e.target.value)}
                />
              </div>
              <div>
                <label className="form-label">Vai trò</label>
                <select
                  className="form-control"
                  value={authorRole}
                  onChange={(e) => setAuthorRole(e.target.value)}
                >
                  <option value="developer">Developer</option>
                  <option value="plugin_bot">Browser Plugin Bot</option>
                  <option value="lead_reviewer">Lead Reviewer</option>
                  <option value="admin">Administrator</option>
                </select>
              </div>
            </div>

            {/* PR Description */}
            <div>
              <label className="form-label">Mô tả / Ghi chú PR</label>
              <textarea
                className="form-control"
                rows={2}
                value={prDescription}
                onChange={(e) => setPrDescription(e.target.value)}
                placeholder="Ghi chú thêm về thay đổi..."
                style={{ resize: 'vertical' }}
              />
            </div>
          </div>

          {/* Action Bar */}
          <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-start', flexWrap: 'wrap' }}>
            <button
              className="btn btn-secondary"
              onClick={handleValidate}
              disabled={isValidating || isCreatingPR}
              style={{ minWidth: '170px' }}
            >
              <CheckCircle2 size={16} />
              <span>{isValidating ? 'Đang kiểm tra...' : `Validate ${mode.toUpperCase()} Schema`}</span>
            </button>

            <button
              className="btn btn-primary"
              onClick={handleCreatePullRequest}
              disabled={isCreatingPR || isValidating || (isLockedFile && code.trim() === initialCode.trim())}
              title={isLockedFile && code.trim() === initialCode.trim() ? 'Vui lòng chỉnh sửa mã nguồn trước khi tạo Pull Request' : 'Lưu File & Tạo PR'}
              style={{
                minWidth: '200px',
                opacity: isCreatingPR || isValidating || (isLockedFile && code.trim() === initialCode.trim()) ? 0.5 : 1,
                cursor: isCreatingPR || isValidating || (isLockedFile && code.trim() === initialCode.trim()) ? 'not-allowed' : 'pointer'
              }}
            >
              <GitPullRequest size={16} />
              <span>{isCreatingPR ? 'Đang tạo Pull Request...' : 'Lưu File & Tạo PR'}</span>
            </button>
          </div>
        </div>
      )}

      {/* RIGHT: Visualizer */}
      {viewMode !== 'code' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', height: '100%', minWidth: 0, gridColumn: viewMode === 'flow' ? '1 / -1' : undefined }}>
          <div className="card" style={{ padding: '0', display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border-subtle)', background: 'rgba(255, 255, 255, 0.02)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Sparkles size={18} color="#06b6d4" />
                <h3 style={{ fontSize: '1rem', fontWeight: 600 }}>Flow Trực Giao Hóa</h3>
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Real-time React Flow</div>
            </div>
            <div style={{ flex: 1, position: 'relative' }}>
              <YamlVisualizer code={code} mode={mode as 'action' | 'blueprint'} />
            </div>
          </div>
        </div>
      )}
    </div>
  </div>
  );
};
