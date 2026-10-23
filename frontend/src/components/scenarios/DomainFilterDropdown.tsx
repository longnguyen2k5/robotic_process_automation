import React, { useState, useRef, useEffect } from 'react';
import { Search, ChevronDown, Check, Layers, Folder, Shield, X } from 'lucide-react';

interface DomainFilterDropdownProps {
  domains: string[];
  selectedDomain: string;
  onSelectDomain: (domain: string) => void;
  label?: string;
}

export const DomainFilterDropdown: React.FC<DomainFilterDropdownProps> = ({
  domains,
  selectedDomain,
  onSelectDomain,
  label = 'Domain',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const dropdownRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  // Close when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen]);

  // Focus search input when opened
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => {
        searchInputRef.current?.focus();
      }, 50);
    } else {
      setSearchQuery('');
    }
  }, [isOpen]);

  // Helper to render domain icons consistently
  const renderDomainIcon = (dom: string, size = 14) => {
    if (dom === 'ALL') {
      return <Layers size={size} color="#818cf8" style={{ flexShrink: 0 }} />;
    }
    if (dom === '_system') {
      return <Shield size={size} color="#94a3b8" style={{ flexShrink: 0 }} />;
    }
    return <Folder size={size} color="#818cf8" style={{ flexShrink: 0 }} />;
  };

  const getDisplayLabel = (dom: string) => {
    if (dom === 'ALL') return 'Tất cả (ALL)';
    return dom;
  };

  // Distinct concrete domains excluding 'ALL'
  const concreteDomains = domains.filter((d) => d !== 'ALL');

  // Filter concrete domains based on search query
  const filteredDomains = concreteDomains.filter((d) => {
    if (!searchQuery.trim()) return true;
    return d.toLowerCase().includes(searchQuery.toLowerCase().trim());
  });

  const isAllOptionMatch = !searchQuery.trim() || 'tất cả all'.includes(searchQuery.toLowerCase().trim());

  return (
    <div
      ref={dropdownRef}
      style={{
        position: 'relative',
        display: 'inline-block',
        zIndex: isOpen ? 100 : 1,
      }}
    >
      {/* Trigger Button */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          padding: '8px 16px',
          borderRadius: '8px',
          border: isOpen ? '1px solid #6366f1' : '1px solid #334155',
          background: isOpen ? 'rgba(99, 102, 241, 0.12)' : '#0f172a',
          color: '#f8fafc',
          cursor: 'pointer',
          fontSize: '0.85rem',
          fontWeight: 500,
          transition: 'all 0.15s ease',
          boxShadow: isOpen ? '0 0 0 2px rgba(99, 102, 241, 0.2)' : 'none',
          minWidth: '220px',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
          {renderDomainIcon(selectedDomain, 15)}
          <span style={{ color: '#94a3b8', fontSize: '0.8rem', flexShrink: 0 }}>{label}:</span>
          <span
            style={{
              fontWeight: 600,
              color: selectedDomain === 'ALL' ? '#cbd5e1' : '#a5b4fc',
              fontFamily: selectedDomain === 'ALL' ? 'inherit' : 'monospace',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {getDisplayLabel(selectedDomain)}
          </span>
        </div>
        <ChevronDown
          size={14}
          color="#94a3b8"
          style={{
            flexShrink: 0,
            transition: 'transform 0.2s ease',
            transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
          }}
        />
      </button>

      {/* Dropdown Menu Popup */}
      {isOpen && (
        <div
          style={{
            position: 'absolute',
            top: 'calc(100% + 6px)',
            left: 0,
            zIndex: 9999,
            width: '280px',
            background: '#1e293b',
            border: '1px solid #475569',
            borderRadius: '10px',
            boxShadow: '0 12px 28px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.08)',
            overflow: 'hidden',
          }}
        >
          {/* Search Input Bar */}
          <div
            style={{
              padding: '10px 12px',
              borderBottom: '1px solid #334155',
              background: 'rgba(15, 23, 42, 0.7)',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
            }}
          >
            <Search size={14} color="#94a3b8" />
            <input
              ref={searchInputRef}
              type="text"
              placeholder="Tìm kiếm domain..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                background: 'transparent',
                border: 'none',
                outline: 'none',
                color: '#f8fafc',
                fontSize: '0.85rem',
                width: '100%',
              }}
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: '#94a3b8',
                  cursor: 'pointer',
                  padding: '2px',
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                <X size={13} />
              </button>
            )}
          </div>

          {/* Pinned "Tất cả (ALL)" Option */}
          {isAllOptionMatch && (
            <div style={{ padding: '6px 6px 0 6px' }}>
              <button
                type="button"
                onClick={() => {
                  onSelectDomain('ALL');
                  setIsOpen(false);
                }}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  width: '100%',
                  padding: '8px 12px',
                  borderRadius: '6px',
                  border: 'none',
                  background: selectedDomain === 'ALL'
                    ? 'rgba(99, 102, 241, 0.25)'
                    : 'rgba(255, 255, 255, 0.03)',
                  color: selectedDomain === 'ALL' ? '#a5b4fc' : '#e2e8f0',
                  cursor: 'pointer',
                  fontSize: '0.85rem',
                  textAlign: 'left',
                  transition: 'background 0.12s ease',
                  fontWeight: selectedDomain === 'ALL' ? 600 : 500,
                }}
                onMouseEnter={(e) => {
                  if (selectedDomain !== 'ALL') {
                    e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)';
                  }
                }}
                onMouseLeave={(e) => {
                  if (selectedDomain !== 'ALL') {
                    e.currentTarget.style.background = 'rgba(255, 255, 255, 0.03)';
                  }
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  {renderDomainIcon('ALL', 14)}
                  <span style={{ fontSize: '0.85rem' }}>
                    Tất cả (ALL)
                  </span>
                </div>
                {selectedDomain === 'ALL' && <Check size={14} color="#818cf8" />}
              </button>

              {/* Separator between ALL and Domain list */}
              <div
                style={{
                  height: '1px',
                  background: '#334155',
                  margin: '6px 4px 4px 4px',
                }}
              />
            </div>
          )}

          {/* Concrete Domain Items List */}
          <div
            style={{
              maxHeight: '220px',
              overflowY: 'auto',
              padding: '4px 6px 6px 6px',
            }}
          >
            {filteredDomains.length === 0 && !isAllOptionMatch ? (
              <div
                style={{
                  padding: '16px',
                  textAlign: 'center',
                  color: '#64748b',
                  fontSize: '0.8rem',
                }}
              >
                Không tìm thấy domain nào khớp với "{searchQuery}"
              </div>
            ) : (
              filteredDomains.map((dom) => {
                const isSelected = selectedDomain === dom;
                return (
                  <button
                    key={dom}
                    type="button"
                    onClick={() => {
                      onSelectDomain(dom);
                      setIsOpen(false);
                    }}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      width: '100%',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      border: 'none',
                      background: isSelected
                        ? 'rgba(99, 102, 241, 0.2)'
                        : 'transparent',
                      color: isSelected ? '#a5b4fc' : '#e2e8f0',
                      cursor: 'pointer',
                      fontSize: '0.85rem',
                      textAlign: 'left',
                      transition: 'background 0.12s ease',
                      fontWeight: isSelected ? 600 : 400,
                    }}
                    onMouseEnter={(e) => {
                      if (!isSelected) {
                        e.currentTarget.style.background = 'rgba(255, 255, 255, 0.05)';
                      }
                    }}
                    onMouseLeave={(e) => {
                      if (!isSelected) {
                        e.currentTarget.style.background = 'transparent';
                      }
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      {renderDomainIcon(dom, 14)}
                      <span
                        style={{
                          fontFamily: 'monospace',
                          fontSize: '0.8rem',
                        }}
                      >
                        {dom}
                      </span>
                      {dom === '_system' && (
                        <span
                          style={{
                            fontSize: '0.65rem',
                            padding: '1px 5px',
                            borderRadius: '4px',
                            background: 'rgba(100, 116, 139, 0.25)',
                            color: '#94a3b8',
                          }}
                        >
                          system
                        </span>
                      )}
                    </div>
                    {isSelected && <Check size={14} color="#818cf8" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};
