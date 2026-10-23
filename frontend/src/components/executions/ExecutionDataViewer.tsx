import React, { useState, useMemo } from 'react';
import { 
  Copy, 
  Check, 
  Download, 
  Maximize2, 
  Minimize2, 
  Search, 
  Table as TableIcon, 
  Code2, 
  FileText, 
  ExternalLink,
} from 'lucide-react';

export interface ExecutionDataViewerProps {
  data: any;
  title?: string;
  badge?: string;
  defaultView?: 'json' | 'table' | 'raw';
  maxHeight?: string;
  variant?: 'emerald' | 'sky' | 'indigo' | 'amber';
  hideHeader?: boolean;
}

/**
 * Cấu trúc bảng chuẩn hóa
 */
interface ParsedTable {
  headers: string[];
  rows: string[][];
  sourceType: 'json_array' | 'tsv' | 'csv' | 'markdown';
}

/**
 * 1. Parse JSON Array of Objects: [ { name: 'A', age: 10 }, { name: 'B', age: 20 } ]
 */
function parseJsonArray(arr: any[]): ParsedTable | null {
  if (!Array.isArray(arr) || arr.length === 0) return null;
  // Kiểm tra nếu các phần tử là Object
  const isAllObjects = arr.every(item => typeof item === 'object' && item !== null && !Array.isArray(item));
  if (!isAllObjects) return null;

  // Lấy danh sách duy nhất tất cả các keys làm Headers
  const headerSet = new Set<string>();
  arr.forEach(item => Object.keys(item).forEach(k => headerSet.add(k)));
  const headers = Array.from(headerSet);
  if (headers.length === 0) return null;

  const rows = arr.map(item => 
    headers.map(h => {
      const val = item[h];
      if (val === undefined || val === null) return '—';
      if (typeof val === 'object') return JSON.stringify(val);
      return String(val);
    })
  );

  return { headers, rows, sourceType: 'json_array' };
}

/**
 * 2. Parse Markdown Table:
 * | Name | Manufacturer | Devices |
 * | --- | --- | --- |
 * | Cisco | Cisco Inc | 13 |
 */
function parseMarkdownTable(str: string): ParsedTable | null {
  if (!str.includes('|') || !str.includes('\n')) return null;

  const lines = str.split('\n')
    .map(l => l.trim())
    .filter(l => l.startsWith('|') && l.endsWith('|'));

  if (lines.length < 2) return null;

  // Lọc bỏ dòng phân cách kẻ ngang |---|---|
  const contentLines = lines.filter(l => !/^\|[\s\-:|]+\|$/.test(l));
  if (contentLines.length < 2) return null;

  const parseLine = (l: string) => 
    l.slice(1, -1)
      .split('|')
      .map(cell => cell.trim());

  const headers = parseLine(contentLines[0]);
  const rows = contentLines.slice(1).map(parseLine);

  return { headers, rows, sourceType: 'markdown' };
}

/**
 * 3. Parse CSV hoặc TSV hoặc Delimited Text:
 * Ngăn cách bởi \t (TSV), dấu phẩy , (CSV), hoặc dấu chấm phẩy ; (SSV)
 */
function parseDelimitedString(str: string): ParsedTable | null {
  if (typeof str !== 'string' || !str.includes('\n')) return null;

  // Thử kiểm tra Markdown trước
  const mdTable = parseMarkdownTable(str);
  if (mdTable) return mdTable;

  const lines = str.split('\n')
    .map(line => line.trim())
    .filter(line => {
      if (!line) return false;
      // Lọc các nút UI rác khi cào web
      if (line.includes('Toggle Dropdown') || line.startsWith('Showing ') || line.startsWith('Per Page')) {
        return false;
      }
      return true;
    });

  if (lines.length < 2) return null;

  // Tự động phát hiện delimiter phổ biến nhất: '\t' > ';' > ','
  const firstLine = lines[0];
  let delimiter = '';
  if (firstLine.includes('\t')) delimiter = '\t';
  else if (firstLine.includes(';') && (firstLine.match(/;/g) || []).length >= 2) delimiter = ';';
  else if (firstLine.includes(',') && (firstLine.match(/,/g) || []).length >= 2) delimiter = ',';
  else return null;

  // Tách dòng thành cells
  const rawRows = lines.map(line => {
    // Xử lý đơn giản cho trường hợp có hoặc không có dấu ngoặc kép
    return line.split(delimiter).map(cell => cell.replace(/^["']|["']$/g, '').trim());
  });

  const validRows = rawRows.filter(r => r.length >= 2);
  if (validRows.length < 2) return null;

  const headers = validRows[0];
  const rows = validRows.slice(1);

  return { 
    headers, 
    rows, 
    sourceType: delimiter === '\t' ? 'tsv' : 'csv' 
  };
}

/**
 * Quét toàn bộ object/mảng data để tìm cấu trúc bảng (JSON Array, TSV, CSV, Markdown)
 */
function findTabularData(data: any): { keyPath: string; table: ParsedTable; raw: string } | null {
  if (!data) return null;

  // 1. Kiểm tra trực tiếp nếu chính data là một mảng Object
  if (Array.isArray(data)) {
    const table = parseJsonArray(data);
    if (table) return { keyPath: 'Root Array', table, raw: JSON.stringify(data, null, 2) };
  }

  // 2. Quét đệ quy trong object
  const checkVal = (val: any, path: string): { keyPath: string; table: ParsedTable; raw: string } | null => {
    if (Array.isArray(val)) {
      const table = parseJsonArray(val);
      if (table) return { keyPath: path, table, raw: JSON.stringify(val, null, 2) };
    } else if (typeof val === 'string') {
      const parsed = parseDelimitedString(val);
      if (parsed) return { keyPath: path, table: parsed, raw: val };
    } else if (typeof val === 'object' && val !== null) {
      for (const k of Object.keys(val)) {
        const res = checkVal(val[k], path ? `${path}.${k}` : k);
        if (res) return res;
      }
    }
    return null;
  };

  return checkVal(data, '');
}


/**
 * Format Syntax Highlighted JSON
 */
function highlightJson(jsonStr: string, searchTerm: string): React.ReactNode {
  const lines = jsonStr.split('\n');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
      {lines.map((line, idx) => {
        const isMatched = searchTerm && line.toLowerCase().includes(searchTerm.toLowerCase());

        // Phân tích cú pháp cơ bản cho JSON key-value
        let renderedLine: React.ReactNode = line;

        // Regex tìm key: "key":
        const keyMatch = line.match(/^(\s*)("([^"]+)")(\s*:\s*)(.*)$/);
        if (keyMatch) {
          const indent = keyMatch[1];
          const rawKey = keyMatch[2];
          const colon = keyMatch[4];
          const val = keyMatch[5];

          let valElement: React.ReactNode = val;

          // Xử lý giá trị
          if (val.startsWith('"')) {
            const isUrl = val.includes('http://') || val.includes('https://');
            const cleanVal = val.replace(/^"|"$/g, '');
            valElement = (
              <span style={{ color: '#34d399' }}>
                {isUrl ? (
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                    <span>"{cleanVal}"</span>
                    <a 
                      href={cleanVal} 
                      target="_blank" 
                      rel="noreferrer" 
                      style={{ color: '#38bdf8', opacity: 0.7, textDecoration: 'none' }}
                      title="Mở liên kết"
                    >
                      <ExternalLink size={11} />
                    </a>
                  </span>
                ) : (
                  val
                )}
              </span>
            );
          } else if (/^-?\d+(\.\d+)?([eE][+-]?\d+)?(?:,)?$/.test(val.trim())) {
            valElement = <span style={{ color: '#f59e0b' }}>{val}</span>;
          } else if (/^(true|false)(?:,)?$/.test(val.trim())) {
            valElement = <span style={{ color: '#a78bfa', fontWeight: 600 }}>{val}</span>;
          } else if (/^null(?:,)?$/.test(val.trim())) {
            valElement = <span style={{ color: '#94a3b8', fontStyle: 'italic' }}>{val}</span>;
          }

          renderedLine = (
            <span>
              <span>{indent}</span>
              <span style={{ color: '#38bdf8', fontWeight: 500 }}>{rawKey}</span>
              <span style={{ color: '#64748b' }}>{colon}</span>
              {valElement}
            </span>
          );
        } else {
          // Các dòng ngoặc {, }, [, ]
          renderedLine = <span style={{ color: '#94a3b8' }}>{line}</span>;
        }

        return (
          <div
            key={idx}
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              background: isMatched ? 'rgba(56, 189, 248, 0.15)' : 'transparent',
              borderLeft: isMatched ? '2px solid #38bdf8' : '2px solid transparent',
              minHeight: '20px',
              paddingLeft: '4px',
            }}
          >
            <span
              style={{
                width: '42px',
                minWidth: '42px',
                textAlign: 'right',
                paddingRight: '14px',
                userSelect: 'none',
                color: isMatched ? '#38bdf8' : '#334155',
                fontSize: '0.73rem',
                fontFamily: 'var(--font-mono)',
              }}
            >
              {idx + 1}
            </span>
            <div style={{ flex: 1, whiteSpace: 'pre', paddingRight: '12px' }}>
              {renderedLine}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export const ExecutionDataViewer: React.FC<ExecutionDataViewerProps> = ({
  data,
  title,
  badge,
  defaultView = 'json',
  maxHeight = '360px',
  variant = 'emerald',
  hideHeader = false,
}) => {
  const [copied, setCopied] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [viewMode, setViewMode] = useState<'json' | 'table' | 'raw'>(defaultView);

  // Chuỗi JSON định dạng chuẩn
  const jsonString = useMemo(() => {
    if (data === undefined || data === null) return 'null';
    try {
      return JSON.stringify(data, null, 2);
    } catch {
      return String(data);
    }
  }, [data]);

  // Tìm bảng dữ liệu đa năng trong payload (JSON Array, TSV, CSV, Markdown)
  const detectedTable = useMemo(() => findTabularData(data), [data]);

  // Tính số lượng keys và byte size
  const metaStats = useMemo(() => {
    if (!data) return { keyCount: 0, sizeText: '0 B' };
    const keyCount = typeof data === 'object' ? Object.keys(data).length : 1;
    const bytes = new Blob([jsonString]).size;
    let sizeText = `${bytes} B`;
    if (bytes >= 1024) sizeText = `${(bytes / 1024).toFixed(1)} KB`;
    return { keyCount, sizeText };
  }, [data, jsonString]);

  // Xử lý sao chép
  const handleCopy = () => {
    navigator.clipboard.writeText(jsonString);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Xử lý tải về
  const handleDownload = () => {
    const blob = new Blob([jsonString], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title ? title.toLowerCase().replace(/\s+/g, '_') : 'execution_data'}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  // Màu sắc chủ đạo theo variant
  const accentColor = 
    variant === 'emerald' ? '#10b981' :
    variant === 'sky' ? '#0ea5e9' :
    variant === 'indigo' ? '#6366f1' : '#f59e0b';

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        borderRadius: '10px',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        background: '#070b14',
        boxShadow: '0 4px 20px rgba(0, 0, 0, 0.35)',
        overflow: 'hidden',
        transition: 'all 0.25s cubic-bezier(0.16, 1, 0.3, 1)',
      }}
    >
      {/* 1. Header Toolbar */}
      {!hideHeader && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '10px 14px',
            background: '#0b1120',
            borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
            flexWrap: 'wrap',
            gap: '10px',
          }}
        >
          {/* Trái: Tiêu đề, Badge & Thống kê */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            {title && (
              <span style={{ fontSize: '0.82rem', fontWeight: 600, color: '#f1f5f9', display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: accentColor }} />
                {title}
              </span>
            )}

            {badge && (
              <span
                style={{
                  fontSize: '0.7rem',
                  padding: '1px 7px',
                  borderRadius: '12px',
                  background: 'rgba(255, 255, 255, 0.06)',
                  color: '#94a3b8',
                  fontWeight: 500,
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                }}
              >
                {badge}
              </span>
            )}

            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.72rem', color: '#64748b' }}>
              <span>{metaStats.keyCount} trường</span>
              <span>•</span>
              <span>{metaStats.sizeText}</span>
            </div>
          </div>

          {/* Phải: Search + View Modes + Action Buttons */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {/* Search Filter Input */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                background: 'rgba(0, 0, 0, 0.35)',
                border: '1px solid rgba(255, 255, 255, 0.08)',
                borderRadius: '6px',
                padding: '3px 8px',
                width: '140px',
              }}
            >
              <Search size={12} color="#64748b" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Tìm từ khóa..."
                style={{
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  color: '#f8fafc',
                  fontSize: '0.72rem',
                  width: '100%',
                }}
              />
            </div>

            {/* View Switcher (JSON / Table / Raw) */}
            <div
              style={{
                display: 'flex',
                background: 'rgba(0, 0, 0, 0.3)',
                padding: '2px',
                borderRadius: '6px',
                border: '1px solid rgba(255, 255, 255, 0.06)',
              }}
            >
              <button
                type="button"
                onClick={() => setViewMode('json')}
                title="Xem dạng cấu trúc JSON"
                style={{
                  background: viewMode === 'json' ? 'rgba(255, 255, 255, 0.12)' : 'transparent',
                  border: 'none',
                  color: viewMode === 'json' ? '#ffffff' : '#64748b',
                  borderRadius: '4px',
                  padding: '3px 7px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <Code2 size={12} />
                <span>JSON</span>
              </button>

              {detectedTable && (
                <button
                  type="button"
                  onClick={() => setViewMode('table')}
                  title={`Xem dạng bảng trích xuất [${detectedTable.table.sourceType.toUpperCase()}] (${detectedTable.keyPath})`}
                  style={{
                    background: viewMode === 'table' ? 'rgba(16, 185, 129, 0.2)' : 'transparent',
                    border: 'none',
                    color: viewMode === 'table' ? '#34d399' : '#64748b',
                    borderRadius: '4px',
                    padding: '3px 7px',
                    fontSize: '0.72rem',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  <TableIcon size={12} />
                  <span>Bảng ({detectedTable.table.rows.length})</span>
                </button>
              )}

              <button
                type="button"
                onClick={() => setViewMode('raw')}
                title="Xem dạng văn bản thô (Plain Text)"
                style={{
                  background: viewMode === 'raw' ? 'rgba(255, 255, 255, 0.12)' : 'transparent',
                  border: 'none',
                  color: viewMode === 'raw' ? '#ffffff' : '#64748b',
                  borderRadius: '4px',
                  padding: '3px 7px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <FileText size={12} />
                <span>Thô</span>
              </button>
            </div>

            {/* Quick Actions */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <button
                type="button"
                onClick={handleCopy}
                title="Sao chép toàn bộ JSON"
                style={{
                  background: copied ? 'rgba(16, 185, 129, 0.15)' : 'rgba(255, 255, 255, 0.05)',
                  border: '1px solid',
                  borderColor: copied ? 'rgba(16, 185, 129, 0.3)' : 'rgba(255, 255, 255, 0.08)',
                  color: copied ? '#34d399' : '#94a3b8',
                  borderRadius: '6px',
                  padding: '4px 8px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  transition: 'all 0.15s ease',
                }}
              >
                {copied ? <Check size={12} /> : <Copy size={12} />}
                <span>{copied ? 'Đã chép!' : 'Chép'}</span>
              </button>

              <button
                type="button"
                onClick={handleDownload}
                title="Tải tệp JSON về máy"
                style={{
                  background: 'rgba(255, 255, 255, 0.05)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  color: '#94a3b8',
                  borderRadius: '6px',
                  padding: '4px 7px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                <Download size={12} />
              </button>

              <button
                type="button"
                onClick={() => setIsExpanded(!isExpanded)}
                title={isExpanded ? 'Thu nhỏ chiều cao' : 'Mở rộng chiều cao toàn diện'}
                style={{
                  background: isExpanded ? 'rgba(99, 102, 241, 0.2)' : 'rgba(255, 255, 255, 0.05)',
                  border: '1px solid',
                  borderColor: isExpanded ? 'rgba(99, 102, 241, 0.4)' : 'rgba(255, 255, 255, 0.08)',
                  color: isExpanded ? '#818cf8' : '#94a3b8',
                  borderRadius: '6px',
                  padding: '4px 7px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                {isExpanded ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 2. Main Content Viewport có Vertical Scroller chuyên biệt */}
      <div
        className="custom-terminal-scroll"
        style={{
          maxHeight: isExpanded ? '650px' : maxHeight,
          minHeight: '120px',
          overflowY: 'auto',
          overflowX: 'auto',
          padding: viewMode === 'table' ? '12px' : '10px 0',
          position: 'relative',
          transition: 'max-height 0.25s ease',
        }}
      >
        {/* VIEW 1: SYNTAX HIGHLIGHTED JSON */}
        {viewMode === 'json' && (
          <div
            style={{
              fontSize: '0.78rem',
              fontFamily: 'var(--font-mono)',
              lineHeight: 1.6,
              color: '#e2e8f0',
            }}
          >
            {highlightJson(jsonString, searchTerm)}
          </div>
        )}

        {/* VIEW 2: UNIVERSAL TABULAR TABLE VIEW */}
        {viewMode === 'table' && detectedTable && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '6px 10px',
                background: 'rgba(16, 185, 129, 0.08)',
                border: '1px solid rgba(16, 185, 129, 0.2)',
                borderRadius: '6px',
                fontSize: '0.74rem',
                color: '#34d399',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span>Trích xuất từ: <strong>{detectedTable.keyPath}</strong></span>
                <span
                  style={{
                    fontSize: '0.66rem',
                    padding: '1px 5px',
                    borderRadius: '3px',
                    background: 'rgba(16, 185, 129, 0.2)',
                    fontWeight: 700,
                  }}
                >
                  {detectedTable.table.sourceType.toUpperCase()}
                </span>
              </div>
              <span style={{ color: '#94a3b8' }}>{detectedTable.table.rows.length} dòng dữ liệu • {detectedTable.table.headers.length} cột</span>
            </div>

            <div style={{ overflowX: 'auto', borderRadius: '6px', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.75rem', textAlign: 'left' }}>
                <thead>
                  <tr style={{ background: '#0f172a', borderBottom: '1px solid rgba(255, 255, 255, 0.1)' }}>
                    <th style={{ padding: '8px 12px', color: '#64748b', width: '36px' }}>#</th>
                    {detectedTable.table.headers.map((h, i) => (
                      <th key={i} style={{ padding: '8px 12px', color: '#38bdf8', fontWeight: 600, letterSpacing: '0.02em' }}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {detectedTable.table.rows.map((row, rIdx) => {
                    const rowText = row.join(' ').toLowerCase();
                    const isMatched = searchTerm && rowText.includes(searchTerm.toLowerCase());

                    return (
                      <tr
                        key={rIdx}
                        style={{
                          borderBottom: '1px solid rgba(255, 255, 255, 0.04)',
                          background: isMatched ? 'rgba(56, 189, 248, 0.15)' : rIdx % 2 === 0 ? 'rgba(255, 255, 255, 0.015)' : 'transparent',
                        }}
                      >
                        <td style={{ padding: '7px 12px', color: '#475569', fontSize: '0.7rem', fontFamily: 'var(--font-mono)' }}>
                          {rIdx + 1}
                        </td>
                        {row.map((cell, cIdx) => (
                          <td
                            key={cIdx}
                            style={{
                              padding: '7px 12px',
                              color: cell === '—' ? '#64748b' : '#f1f5f9',
                              fontFamily: 'var(--font-mono)',
                            }}
                          >
                            {cell}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* VIEW 3: RAW UNESCAPED STRING */}
        {viewMode === 'raw' && (
          <div style={{ padding: '0 16px' }}>
            <pre
              style={{
                margin: 0,
                fontSize: '0.78rem',
                fontFamily: 'var(--font-mono)',
                color: '#34d399',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
                lineHeight: 1.6,
              }}
            >
              {typeof data === 'string' 
                ? data 
                : detectedTable 
                  ? detectedTable.raw 
                  : jsonString}
            </pre>
          </div>
        )}
      </div>

      {/* 3. Footer Status Bar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '6px 14px',
          background: '#090e1a',
          borderTop: '1px solid rgba(255, 255, 255, 0.05)',
          fontSize: '0.7rem',
          color: '#64748b',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ color: '#94a3b8' }}>
            {viewMode === 'json' ? 'JSON Structure' : viewMode === 'table' ? 'Tabular Preview' : 'Raw Multiline Text'}
          </span>
          {searchTerm && (
            <span style={{ color: '#38bdf8' }}>• Đang lọc: "{searchTerm}"</span>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span>Vertical Scroll: Active</span>
          <span>UTF-8</span>
        </div>
      </div>
    </div>
  );
};
