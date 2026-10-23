import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitPullRequest,
  Search,
  Filter,
  RefreshCw,
  Eye,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
} from 'lucide-react';
import { gitopsApi } from '../../services/gitops_api';
import { PullRequest } from '../../types/gitops';

export const PullRequestListPage: React.FC = () => {
  const navigate = useNavigate();
  const [prs, setPrs] = useState<PullRequest[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);

  // Sorting
  const [sortField, setSortField] = useState<'id' | 'title' | 'created_at'>('created_at');
  const [sortAsc, setSortAsc] = useState<boolean>(false);

  // Thống kê số lượng theo từng trạng thái
  const counts = useMemo(() => {
    return {
      all: prs.length,
      open: prs.filter((p) => p.status === 'OPEN').length,
      merged: prs.filter((p) => p.status === 'MERGED').length,
      rejected: prs.filter((p) => p.status === 'REJECTED').length,
    };
  }, [prs]);

  const fetchPRs = async (silent = false) => {
    if (!silent) {
      setIsLoading(true);
    } else {
      setIsRefreshing(true);
    }
    try {
      const data = await gitopsApi.listPRs();
      setPrs((prev) => {
        const prevKey = prev.map((p) => `${p.id}_${p.status}_${p.title}`).join('|');
        const newKey = data.map((p) => `${p.id}_${p.status}_${p.title}`).join('|');
        if (prevKey === newKey) {
          return prev;
        }
        return data;
      });
    } catch (err) {
      console.error('Lỗi khi tải PRs:', err);
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchPRs(false);
  }, []);

  // Polling định kỳ mỗi 5s
  useEffect(() => {
    if (!autoRefresh) return;
    const timer = setInterval(() => {
      fetchPRs(true);
    }, 5000);
    return () => clearInterval(timer);
  }, [autoRefresh]);

  const handleSort = (field: 'id' | 'title' | 'created_at') => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(field === 'title');
    }
  };

  // Search và Sort
  const displayPRs = useMemo(() => {
    let result = prs;

    if (statusFilter) {
      result = result.filter((p) => p.status === statusFilter);
    }

    if (searchTerm.trim()) {
      const q = searchTerm.toLowerCase().trim();
      result = result.filter((pr) => {
        return (
          pr.title.toLowerCase().includes(q) ||
          (pr.description && pr.description.toLowerCase().includes(q)) ||
          pr.author.toLowerCase().includes(q) ||
          pr.source_branch.toLowerCase().includes(q) ||
          String(pr.id).includes(q)
        );
      });
    }

    result = [...result].sort((a, b) => {
      let cmp = 0;
      if (sortField === 'id') {
        cmp = a.id - b.id;
      } else if (sortField === 'title') {
        cmp = a.title.localeCompare(b.title);
      } else if (sortField === 'created_at') {
        cmp = new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
      }
      return sortAsc ? cmp : -cmp;
    });

    return result;
  }, [prs, statusFilter, searchTerm, sortField, sortAsc]);

  const renderSortIcon = (field: 'id' | 'title' | 'created_at') => {
    if (sortField !== field) {
      return <ArrowUpDown size={12} style={{ opacity: 0.4, marginLeft: '4px' }} />;
    }
    return sortAsc ? (
      <ArrowUp size={12} style={{ color: 'var(--accent-cyan)', marginLeft: '4px' }} />
    ) : (
      <ArrowDown size={12} style={{ color: 'var(--accent-cyan)', marginLeft: '4px' }} />
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h1 style={{ fontSize: '1.75rem' }}>Pull Requests</h1>
            <span
              style={{
                fontSize: '0.75rem',
                fontWeight: 700,
                padding: '3px 10px',
                borderRadius: '12px',
                background: 'rgba(99, 102, 241, 0.15)',
                color: '#a5b4fc',
                border: '1px solid rgba(99, 102, 241, 0.3)',
              }}
            >
              {counts.all} pull requests
            </span>
            {isRefreshing && (
              <span
                style={{
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  padding: '3px 10px',
                  borderRadius: '12px',
                  background: 'rgba(56, 189, 248, 0.12)',
                  color: '#38bdf8',
                  border: '1px solid rgba(56, 189, 248, 0.25)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
              >
                <RefreshCw size={12} className="animate-spin" />
                <span>Đang cập nhật...</span>
              </span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setAutoRefresh(!autoRefresh)}
            style={{
              padding: '8px 14px',
              fontSize: '0.8rem',
              borderColor: autoRefresh ? 'rgba(16, 185, 129, 0.4)' : undefined,
              color: autoRefresh ? '#34d399' : undefined,
            }}
          >
            <span>Tự động làm mới: {autoRefresh ? 'BẬT' : 'TẮT'}</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => fetchPRs(false)}
            disabled={isLoading}
            title="Tải lại danh sách"
            style={{ padding: '8px 12px' }}
          >
            <RefreshCw size={16} className={isLoading ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      {/* Filter & Search Toolbar */}
      <div
        className="glass-panel"
        style={{
          padding: '16px 20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '16px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          {[
            { key: '', label: 'Tất cả', count: counts.all },
            { key: 'OPEN', label: 'Đang mở', count: counts.open },
            { key: 'MERGED', label: 'Đã duyệt', count: counts.merged },
            { key: 'REJECTED', label: 'Từ chối', count: counts.rejected },
          ].map((tab) => {
            const isActive = statusFilter === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                className={`btn ${isActive ? 'btn-primary' : 'btn-secondary'}`}
                style={{
                  fontSize: '0.8rem',
                  padding: '7px 14px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
                onClick={() => setStatusFilter(tab.key)}
              >
                <span>{tab.label}</span>
                <span
                  style={{
                    fontSize: '0.7rem',
                    padding: '1px 6px',
                    borderRadius: '10px',
                    background: isActive ? 'rgba(255,255,255,0.25)' : 'rgba(0,0,0,0.25)',
                    color: isActive ? '#ffffff' : 'var(--text-muted)',
                    fontWeight: 700,
                  }}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Search Box */}
        <div style={{ position: 'relative', width: '320px' }}>
          <Search
            size={16}
            style={{
              position: 'absolute',
              left: '12px',
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--text-muted)',
            }}
          />
          <input
            type="text"
            className="input-control"
            placeholder="Tìm theo tiêu đề, tác giả..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{ paddingLeft: '36px', height: '38px', fontSize: '0.875rem' }}
          />
        </div>
      </div>

      {/* Table Panel */}
      <div className="glass-panel" style={{ overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
          <thead>
            <tr
              style={{
                borderBottom: '1px solid var(--border-subtle)',
                background: 'rgba(255, 255, 255, 0.02)',
                color: 'var(--text-muted)',
                fontSize: '0.75rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
              }}
            >
              <th
                onClick={() => handleSort('id')}
                style={{ padding: '14px 18px', cursor: 'pointer', userSelect: 'none', width: '80px' }}
              >
                <div style={{ display: 'flex', alignItems: 'center' }}>
                  <span>ID</span>
                  {renderSortIcon('id')}
                </div>
              </th>
              <th
                onClick={() => handleSort('title')}
                style={{ padding: '14px 18px', cursor: 'pointer', userSelect: 'none' }}
              >
                <div style={{ display: 'flex', alignItems: 'center' }}>
                  <span>Tiêu Đề Pull Request</span>
                  {renderSortIcon('title')}
                </div>
              </th>
              <th style={{ padding: '14px 18px' }}>Trạng Thái</th>
              <th style={{ padding: '14px 18px' }}>Tác Giả</th>
              <th
                onClick={() => handleSort('created_at')}
                style={{ padding: '14px 18px', cursor: 'pointer', userSelect: 'none' }}
              >
                <div style={{ display: 'flex', alignItems: 'center' }}>
                  <span>Thời Điểm Tạo</span>
                  {renderSortIcon('created_at')}
                </div>
              </th>
              <th style={{ padding: '14px 18px', textAlign: 'right' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  Đang tải danh sách Pull Requests...
                </td>
              </tr>
            ) : displayPRs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  {searchTerm
                    ? `Không tìm thấy Pull Request nào khớp với "${searchTerm}".`
                    : 'Chưa có Pull Request nào.'}
                </td>
              </tr>
            ) : (
              displayPRs.map((pr) => {
                const isOpen = pr.status === 'OPEN';
                const isMerged = pr.status === 'MERGED';
                const isRejected = pr.status === 'REJECTED';

                return (
                  <tr
                    key={pr.id}
                    onClick={() => navigate(`/gitops/prs/${pr.id}`)}
                    style={{
                      borderBottom: '1px solid var(--border-subtle)',
                      background: 'transparent',
                      cursor: 'pointer',
                      transition: 'background 0.15s ease',
                    }}
                    onMouseEnter={(e) => {
                      (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.03)';
                    }}
                    onMouseLeave={(e) => {
                      (e.currentTarget as HTMLElement).style.background = 'transparent';
                    }}
                  >
                    {/* ID */}
                    <td style={{ padding: '14px 18px', fontWeight: 700, color: 'var(--accent-indigo)', fontFamily: 'var(--font-mono)' }}>
                      #{pr.id}
                    </td>

                    {/* Title & Description */}
                    <td style={{ padding: '14px 18px' }}>
                      <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                        {pr.title}
                      </div>
                      {pr.description && (
                        <div
                          style={{
                            fontSize: '0.78rem',
                            color: 'var(--text-muted)',
                            marginTop: '2px',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '420px',
                          }}
                        >
                          {pr.description}
                        </div>
                      )}
                    </td>

                    {/* Status badge */}
                    <td style={{ padding: '14px 18px' }}>
                      <span
                        style={{
                          fontSize: '0.72rem',
                          fontWeight: 700,
                          padding: '2px 8px',
                          borderRadius: '4px',
                          background: isMerged
                            ? 'rgba(16, 185, 129, 0.15)'
                            : isOpen
                              ? 'rgba(99, 102, 241, 0.15)'
                              : 'rgba(244, 63, 94, 0.15)',
                          color: isMerged ? '#34d399' : isOpen ? '#a5b4fc' : '#fb7185',
                          border: `1px solid ${
                            isMerged
                              ? 'rgba(16, 185, 129, 0.3)'
                              : isOpen
                                ? 'rgba(99, 102, 241, 0.3)'
                                : 'rgba(244, 63, 94, 0.3)'
                          }`,
                        }}
                      >
                        {pr.status}
                      </span>
                    </td>

                    {/* Author */}
                    <td style={{ padding: '14px 18px' }}>
                      <div style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>{pr.author}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{pr.role || 'Contributor'}</div>
                    </td>

                    {/* Created at */}
                    <td style={{ padding: '14px 18px', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {new Date(pr.created_at).toLocaleString('vi-VN')}
                    </td>

                    {/* Actions */}
                    <td style={{ padding: '14px 18px', textAlign: 'right' }}>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: '6px 12px', fontSize: '0.75rem' }}
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/gitops/prs/${pr.id}`);
                        }}
                      >
                        <Eye size={13} />
                        <span>Review</span>
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
