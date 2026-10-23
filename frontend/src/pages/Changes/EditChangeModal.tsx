import React, { useState, useEffect } from 'react';
import { X, Save, AlertCircle, Sparkles, Loader2, Info, Copy, Check, AlertTriangle } from 'lucide-react';
import { ChangeItem } from '../../types/change';
import { FormFieldDefinition } from '../../types/compiler';
import { compilerApi } from '../../services/compiler_api';
import { changeApi } from '../../services/change_api';

interface EditChangeModalProps {
  change: ChangeItem | null;
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (updated: ChangeItem) => void;
}

export const EditChangeModal: React.FC<EditChangeModalProps> = ({
  change,
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [name, setName] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [inputs, setInputs] = useState<Record<string, any>>({});
  const [formFields, setFormFields] = useState<FormFieldDefinition[]>([]);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  
  const [isLoadingSchema, setIsLoadingSchema] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !change) return;

    setName(change.name);
    setDescription(change.description || '');
    setInputs({ ...(change.inputs || {}) });
    setErrorMessage(null);
    setCopiedKey(null);
    setIsLoadingSchema(true);

    compilerApi
      .inspectBlueprint(change.blueprint_id)
      .then((res) => {
        setFormFields(res.form_fields || []);
      })
      .catch((err) => {
        setErrorMessage(`Không thể nạp cấu trúc form của Blueprint: ${err.message}`);
        setFormFields([]);
      })
      .finally(() => setIsLoadingSchema(false));
  }, [isOpen, change]);

  if (!isOpen || !change) return null;

  // Tính toán các trường thiếu và thừa dựa trên Blueprint hiện tại
  const blueprintFieldNames = new Set(formFields.map((f) => f.name));
  const missingFields = formFields.filter(
    (f) => f.required && (inputs[f.name] === undefined || inputs[f.name] === null || String(inputs[f.name]).trim() === '')
  );
  const obsoleteEntries = Object.entries(change.inputs || {}).filter(
    ([k]) => !blueprintFieldNames.has(k)
  );

  const handleInputChange = (fieldName: string, value: any) => {
    setInputs((prev) => ({ ...prev, [fieldName]: value }));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setErrorMessage('Tên kịch bản không được để trống.');
      return;
    }

    // Kiểm tra các trường bắt buộc từ Blueprint
    if (missingFields.length > 0) {
      setErrorMessage(
        `Blueprint mới yêu cầu thêm trường [${missingFields.map((f) => f.name).join(', ')}]. Vui lòng điền giá trị trước khi lưu.`
      );
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);

    try {
      // Chỉ lưu các trường thuộc Blueprint (loại bỏ trường cũ sau khi người dùng đã xem và cập nhật)
      const sanitizedInputs: Record<string, any> = {};
      for (const field of formFields) {
        if (inputs[field.name] !== undefined) {
          sanitizedInputs[field.name] = inputs[field.name];
        }
      }

      const updated = await changeApi.updateChange(change.id, {
        name: name.trim(),
        description: description.trim() || undefined,
        inputs: sanitizedInputs,
      });
      onSuccess(updated);
      onClose();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi cập nhật kịch bản Change.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        backdropFilter: 'blur(6px)',
        zIndex: 1000,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '24px',
      }}
    >
      <div
        className="glass-panel"
        style={{
          width: '100%',
          maxWidth: '720px',
          maxHeight: '90vh',
          display: 'flex',
          flexDirection: 'column',
          borderRadius: 'var(--radius-lg)',
          overflow: 'hidden',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.6)',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: '20px 24px',
            borderBottom: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: 'rgba(255, 255, 255, 0.02)',
          }}
        >
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--accent-indigo)', textTransform: 'uppercase' }}>
              Chỉnh Sửa Kịch Bản
            </div>
            <h2 style={{ fontSize: '1.25rem', marginTop: '2px' }}>{change.name}</h2>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              padding: '6px',
              borderRadius: '6px',
            }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Content Body */}
        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', flex: 1, overflow: 'hidden' }}>
          <div style={{ padding: '24px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '18px', flex: 1 }}>
            {/* Blueprint ID Badge */}
            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              Blueprint liên kết: <code style={{ color: 'var(--accent-cyan)' }}>{change.blueprint_id}</code>
            </div>

            {/* Name & Description */}
            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">
                Tên Kịch Bản (Change Name) <span style={{ color: 'var(--accent-rose)' }}>*</span>
              </label>
              <input
                type="text"
                className="input-control"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Nhập tên kịch bản..."
                required
              />
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Mô Tả / Ghi Chú</label>
              <input
                type="text"
                className="input-control"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Mô tả mục đích kịch bản..."
              />
            </div>

            {/* Cảnh báo thiếu trường mới từ Blueprint */}
            {!isLoadingSchema && missingFields.length > 0 && (
              <div
                style={{
                  padding: '12px 16px',
                  borderRadius: 'var(--radius-md)',
                  background: 'rgba(245, 158, 11, 0.12)',
                  border: '1px solid rgba(245, 158, 11, 0.35)',
                  color: '#fbbf24',
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '10px',
                }}
              >
                <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
                <div>
                  <strong>⚠️ Blueprint mới yêu cầu thêm trường:</strong>{' '}
                  <span>{missingFields.map((f) => `[${f.name}]`).join(', ')}.</span>
                  <div style={{ fontSize: '0.78rem', color: 'rgba(251, 191, 36, 0.85)', marginTop: '2px' }}>
                    Vui lòng điền giá trị cho các trường được đánh dấu viền vàng bên dưới để kích hoạt kịch bản.
                  </div>
                </div>
              </div>
            )}

            {/* Dynamic Inputs Section (Sinh tự động từ Blueprint) */}
            <div style={{ marginTop: '4px' }}>
              <div
                style={{
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: 'var(--text-secondary)',
                  marginBottom: '12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <Sparkles size={16} color="var(--accent-indigo)" />
                <span>Các Tham Số Theo Blueprint (Inputs)</span>
              </div>

              {isLoadingSchema ? (
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '24px 0', justifyContent: 'center', color: 'var(--text-muted)' }}>
                  <Loader2 size={18} className="animate-spin" />
                  <span>Đang tải schema tham số của Blueprint...</span>
                </div>
              ) : formFields.length === 0 ? (
                <div
                  style={{
                    padding: '16px',
                    borderRadius: 'var(--radius-md)',
                    background: 'rgba(255,255,255,0.02)',
                    border: '1px dashed var(--border-subtle)',
                    color: 'var(--text-muted)',
                    fontSize: '0.85rem',
                  }}
                >
                  Blueprint này không có tham số đầu vào yêu cầu.
                </div>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px' }}>
                  {formFields.map((field) => {
                    const isMissing = missingFields.some((f) => f.name === field.name);
                    return (
                      <div key={field.name} className="form-group" style={{ margin: 0 }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
                          <label className="form-label" style={{ margin: 0 }}>
                            {field.label} {field.required && <span style={{ color: 'var(--accent-rose)' }}>*</span>}
                          </label>
                          {isMissing && (
                            <span
                              style={{
                                fontSize: '0.7rem',
                                background: 'rgba(245, 158, 11, 0.2)',
                                color: '#fbbf24',
                                border: '1px solid rgba(245, 158, 11, 0.4)',
                                padding: '1px 6px',
                                borderRadius: '4px',
                                fontWeight: 600,
                              }}
                            >
                              ⚠️ Cần bổ sung
                            </span>
                          )}
                        </div>
                        <input
                          type={field.type === 'password' ? 'password' : field.type === 'number' ? 'number' : 'text'}
                          className="input-control"
                          value={inputs[field.name] ?? ''}
                          onChange={(e) => handleInputChange(field.name, e.target.value)}
                          placeholder={field.placeholder || `Nhập ${field.label.toLowerCase()}...`}
                          required={field.required}
                          style={
                            isMissing
                              ? {
                                  borderColor: 'rgba(245, 158, 11, 0.6)',
                                  boxShadow: '0 0 0 1px rgba(245, 158, 11, 0.2)',
                                }
                              : undefined
                          }
                        />
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Khu vực gom các trường thừa không còn thuộc Blueprint (Chỉ đọc để tham khảo / sao chép) */}
            {!isLoadingSchema && obsoleteEntries.length > 0 && (
              <div
                style={{
                  marginTop: '10px',
                  padding: '14px 16px',
                  borderRadius: 'var(--radius-md)',
                  background: 'rgba(245, 158, 11, 0.04)',
                  border: '1px solid rgba(245, 158, 11, 0.25)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
                  <Info size={16} color="#fbbf24" />
                  <span style={{ fontSize: '0.85rem', fontWeight: 600, color: '#fbbf24' }}>
                    Dữ liệu các trường cũ không còn trong Blueprint ({obsoleteEntries.length})
                  </span>
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '10px' }}>
                  Các trường này từng được lưu nhưng Blueprint hiện tại đã loại bỏ hoặc đổi tên. Bạn có thể xem và sao chép giá trị bên dưới nếu cần:
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  {obsoleteEntries.map(([key, val]) => (
                    <div
                      key={key}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '6px 12px',
                        background: 'rgba(0,0,0,0.3)',
                        borderRadius: '6px',
                        border: '1px solid var(--border-subtle)',
                        fontSize: '0.8rem',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflow: 'hidden' }}>
                        <span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>{key}:</span>
                        <code
                          style={{
                            color: 'var(--accent-cyan)',
                            background: 'rgba(255,255,255,0.05)',
                            padding: '2px 6px',
                            borderRadius: '4px',
                            wordBreak: 'break-all',
                          }}
                        >
                          {typeof val === 'object' ? JSON.stringify(val) : String(val)}
                        </code>
                      </div>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: '3px 8px', fontSize: '0.72rem', display: 'flex', alignItems: 'center', gap: '4px', flexShrink: 0 }}
                        onClick={() => {
                          const textToCopy = typeof val === 'object' ? JSON.stringify(val) : String(val);
                          navigator.clipboard.writeText(textToCopy);
                          setCopiedKey(key);
                          setTimeout(() => setCopiedKey(null), 1500);
                        }}
                        title="Sao chép giá trị"
                      >
                        {copiedKey === key ? (
                          <>
                            <Check size={12} color="#34d399" />
                            <span style={{ color: '#34d399' }}>Đã chép</span>
                          </>
                        ) : (
                          <>
                            <Copy size={12} />
                            <span>Sao chép</span>
                          </>
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {errorMessage && (
              <div
                style={{
                  padding: '12px 16px',
                  borderRadius: 'var(--radius-md)',
                  background: 'rgba(244, 63, 94, 0.15)',
                  border: '1px solid rgba(244, 63, 94, 0.3)',
                  color: '#fb7185',
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <AlertCircle size={18} />
                <span>{errorMessage}</span>
              </div>
            )}
          </div>

          {/* Footer */}
          <div
            style={{
              padding: '16px 24px',
              borderTop: '1px solid var(--border-subtle)',
              display: 'flex',
              justifyContent: 'flex-end',
              gap: '12px',
              background: 'rgba(0,0,0,0.2)',
            }}
          >
            <button type="button" className="btn btn-secondary" onClick={onClose} disabled={isSaving}>
              Hủy
            </button>
            <button type="submit" className="btn btn-primary" disabled={isSaving || isLoadingSchema}>
              <Save size={16} />
              <span>{isSaving ? 'Đang lưu...' : 'Lưu Thay Đổi'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
