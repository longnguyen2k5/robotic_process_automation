import React, { useState, useEffect, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  LayoutDashboard,
  Search,
  Filter,
  RefreshCw,
  Clock,
  ArrowRight,
  Eye,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check,
  Play,
  Layers,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react';
import { executionApi } from '../../services/execution_api';
import { scenarioApi } from '../../services/scenario_api';
import { PlanRunListItem } from '../../types/execution';
import { StatusBadge } from '../../components/common/Badge';
import { DomainFilterDropdown } from '../../components/scenarios/DomainFilterDropdown';

export const ExecutionListPage: React.FC = () => {
  const navigate = useNavigate();

  // Data states
  const [runs, setRuns] = useState<PlanRunListItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(20);
  const [totalPages, setTotalPages] = useState<number>(1);

  // Statistics across all executions
  const [stats, setStats] = useState({
    total: 0,
    running: 0,
    success: 0,
    failed: 0,
  });

  // Filter & Search states
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [debouncedSearch, setDebouncedSearch] = useState<string>('');
  const [domainFilter, setDomainFilter] = useState<string>('');
  const [availableDomains, setAvailableDomains] = useState<string[]>([]);

  // Loading & UX states
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Debounce search query 300ms
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchQuery.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(handler);
  }, [searchQuery]);

  // Load available domains on mount
  useEffect(() => {
    scenarioApi
      .getDomains()
      .then((doms) => setAvailableDomains(doms))
      .catch((err) => console.error('Lỗi khi tải danh sách phân vùng:', err));
  }, []);

  // Fetch KPI statistics across all statuses
  const fetchStats = async () => {
    try {
      const [allRes, runningRes, successRes, failedRes] = await Promise.all([
        executionApi.listExecutions({ page_size: 1 }),
        executionApi.listExecutions({ status: 'RUNNING', page_size: 1 }),
        executionApi.listExecutions({ status: 'SUCCESS', page_size: 1 }),
        executionApi.listExecutions({ status: 'FAILED', page_size: 1 }),
      ]);

      setStats({
        total: allRes.total,
        running: runningRes.total,
        success: successRes.total,
        failed: failedRes.total,
      });
    } catch (err) {
      console.error('Lỗi khi tải thống kê executions:', err);
    }
  };

  // Fetch execution records with current filters
  const fetchRuns = async (silent = false) => {
    if (!silent) {
      setIsLoading(true);
    } else {
      setIsRefreshing(true);
    }

    try {
      const res = await executionApi.listExecutions({
        page,
        page_size: pageSize,
        status: statusFilter || undefined,
        workflow_id: debouncedSearch || undefined,
        blueprint_id: domainFilter || undefined,
      });

      setRuns(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      console.error('Lỗi khi tải lịch sử thực thi:', err);
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  // Trigger data fetch on filter change
  useEffect(() => {
    fetchStats();
  }, []);

  useEffect(() => {
    fetchRuns();
  }, [page, pageSize, statusFilter, domainFilter, debouncedSearch]);

  // Realtime polling (every 4 seconds)
  useEffect(() => {
    const timer = setInterval(() => {
      fetchRuns(true);
      fetchStats();
    }, 4000);

    return () => clearInterval(timer);
  }, [page, pageSize, statusFilter, domainFilter, debouncedSearch]);

  const handleClearFilters = () => {
    setSearchQuery('');
    setDebouncedSearch('');
    setStatusFilter('');
    setDomainFilter('');
    setPage(1);
  };

  const handleCopy = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  // Helpers
  const formatDuration = (ms: number) => {
    if (!ms || ms <= 0) return '0s';
    if (ms < 1000) return `${ms}ms`;
    const sec = (ms / 1000).toFixed(1);
    if (ms < 60000) return `${sec}s`;
    const min = Math.floor(ms / 60000);
    const remSec = ((ms % 60000) / 1000).toFixed(0);
    return `${min}m ${remSec}s`;
  };

  const formatRelativeTime = (isoString: string) => {
    if (!isoString) return '-';
    const date = new Date(isoString);
    const now = new Date();
    const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000);

    if (diffSec < 60) return 'Vừa xong';
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)} phút trước`;
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)} giờ trước`;
    return date.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const parseBlueprint = (blueprintId: string) => {
    if (!blueprintId) return { domain: 'system', name: 'Unknown Blueprint' };
    const parts = blueprintId.split('/');
    if (parts.length >= 4 && parts[0] === 'domains') {
      return {
        domain: parts[1],
        name: parts[parts.length - 1].replace(/\.(yaml|yml)$/, ''),
      };
    }
    return {
      domain: 'default',
      name: blueprintId.split('/').pop() || blueprintId,
    };
  };

  const getDomainBadgeStyle = (domain: string) => {
    switch (domain.toLowerCase()) {
      case 'cpt':
        return { bg: 'rgba(6, 182, 212, 0.12)', color: '#38bdf8', border: 'rgba(6, 182, 212, 0.25)' };
      case 'netbox':
        return { bg: 'rgba(99, 102, 241, 0.12)', color: '#a5b4fc', border: 'rgba(99, 102, 241, 0.25)' };
      case 'kanboard':
        return { bg: 'rgba(245, 158, 11, 0.12)', color: '#fbbf24', border: 'rgba(245, 158, 11, 0.25)' };
      case 'pizza':
        return { bg: 'rgba(16, 185, 129, 0.12)', color: '#34d399', border: 'rgba(16, 185, 129, 0.25)' };
      default:
        return { bg: 'rgba(139, 92, 246, 0.12)', color: '#c084fc', border: 'rgba(139, 92, 246, 0.25)' };
    }
  };

  const successRate =
    stats.total > 0 ? Math.round((stats.success / stats.total) * 100) : 100;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* 1. Header & Quick Actions */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '14px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '10px',
              background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.25), rgba(6, 182, 212, 0.25))',
              border: '1px solid rgba(99, 102, 241, 0.35)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--accent-cyan)',
            }}
          >
            <LayoutDashboard size={20} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <h1 style={{ fontSize: '1.65rem', fontWeight: 700, margin: 0, letterSpacing: '-0.02em' }}>
                Dashboard
              </h1>
              {stats.running > 0 && (
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '2px 8px',
                    borderRadius: '12px',
                    background: 'rgba(6, 182, 212, 0.15)',
                    border: '1px solid rgba(6, 182, 212, 0.3)',
                    color: '#38bdf8',
                    fontSize: '0.72rem',
                    fontWeight: 700,
                  }}
                >
                  <span
                    style={{
                      width: '6px',
                      height: '6px',
                      borderRadius: '50%',
                      background: '#38bdf8',
                      boxShadow: '0 0 6px #38bdf8',
                    }}
                  />
                  {stats.running} đang chạy
                </span>
              )}
            </div>
            <p style={{ margin: '2px 0 0 0', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              Theo dõi và phân tích lịch sử thực thi các quy trình tự động hóa
            </p>
          </div>
        </div>

        {/* Header Actions */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              fetchRuns();
              fetchStats();
            }}
            disabled={isLoading || isRefreshing}
            title="Làm mới danh sách"
            style={{ padding: '8px 12px', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.8rem' }}
          >
            <RefreshCw size={14} className={isRefreshing ? 'animate-spin' : ''} />
            <span>Làm mới</span>
          </button>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate('/dispatcher')}
            style={{ padding: '7px 16px', fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '6px' }}
          >
            <Play size={14} />
            <span>+ Chạy Kịch Bản</span>
          </button>
        </div>
      </div>

      {/* 2. Executive KPI Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
          gap: '14px',
        }}
      >
        {/* Total Runs Card */}
        <div
          onClick={() => {
            setStatusFilter('');
            setPage(1);
          }}
          className="glass-panel"
          style={{
            padding: '16px 18px',
            cursor: 'pointer',
            border: statusFilter === '' ? '1px solid var(--accent-indigo)' : '1px solid var(--border-subtle)',
            background: statusFilter === '' ? 'rgba(99, 102, 241, 0.08)' : 'var(--bg-card)',
            transition: 'all 0.2s ease',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Tất Cả Lượt Chạy</span>
            <div style={{ padding: '5px', borderRadius: '7px', background: 'rgba(99, 102, 241, 0.12)', color: 'var(--accent-indigo)' }}>
              <Layers size={15} />
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px' }}>
            <span style={{ fontSize: '1.65rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
              {stats.total}
            </span>
            <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>phiên</span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
            Toàn bộ lịch sử các lần kích hoạt
          </div>
        </div>

        {/* Running Card */}
        <div
          onClick={() => {
            setStatusFilter('RUNNING');
            setPage(1);
          }}
          className="glass-panel"
          style={{
            padding: '16px 18px',
            cursor: 'pointer',
            border: statusFilter === 'RUNNING' ? '1px solid #38bdf8' : '1px solid var(--border-subtle)',
            background: statusFilter === 'RUNNING' ? 'rgba(6, 182, 212, 0.08)' : 'var(--bg-card)',
            transition: 'all 0.2s ease',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.8rem', color: '#38bdf8', fontWeight: 600 }}>Đang Thực Thi</span>
            <div style={{ padding: '5px', borderRadius: '7px', background: 'rgba(6, 182, 212, 0.12)', color: '#38bdf8' }}>
              <RefreshCw size={15} className={stats.running > 0 ? 'animate-spin' : ''} />
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px' }}>
            <span style={{ fontSize: '1.65rem', fontWeight: 700, color: '#38bdf8', fontFamily: 'var(--font-mono)' }}>
              {stats.running}
            </span>
            <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>tiến trình</span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
            Đang chạy trên máy chủ thực thi
          </div>
        </div>

        {/* Success Card */}
        <div
          onClick={() => {
            setStatusFilter('SUCCESS');
            setPage(1);
          }}
          className="glass-panel"
          style={{
            padding: '16px 18px',
            cursor: 'pointer',
            border: statusFilter === 'SUCCESS' ? '1px solid #34d399' : '1px solid var(--border-subtle)',
            background: statusFilter === 'SUCCESS' ? 'rgba(16, 185, 129, 0.08)' : 'var(--bg-card)',
            transition: 'all 0.2s ease',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.8rem', color: '#34d399', fontWeight: 600 }}>Thành Công</span>
            <div style={{ padding: '5px', borderRadius: '7px', background: 'rgba(16, 185, 129, 0.12)', color: '#34d399' }}>
              <CheckCircle2 size={15} />
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px' }}>
            <span style={{ fontSize: '1.65rem', fontWeight: 700, color: '#34d399', fontFamily: 'var(--font-mono)' }}>
              {stats.success}
            </span>
            <span
              style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                padding: '1px 6px',
                borderRadius: '4px',
                background: 'rgba(16, 185, 129, 0.15)',
                color: '#34d399',
              }}
            >
              {successRate}% tỉ lệ đạt
            </span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
            Quy trình hoàn tất thành công
          </div>
        </div>

        {/* Failed Card */}
        <div
          onClick={() => {
            setStatusFilter('FAILED');
            setPage(1);
          }}
          className="glass-panel"
          style={{
            padding: '16px 18px',
            cursor: 'pointer',
            border: statusFilter === 'FAILED' ? '1px solid #fb7185' : '1px solid var(--border-subtle)',
            background: statusFilter === 'FAILED' ? 'rgba(244, 63, 94, 0.08)' : 'var(--bg-card)',
            transition: 'all 0.2s ease',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.8rem', color: '#fb7185', fontWeight: 600 }}>Gặp Lỗi / Hủy</span>
            <div style={{ padding: '5px', borderRadius: '7px', background: 'rgba(244, 63, 94, 0.12)', color: '#fb7185' }}>
              <AlertCircle size={15} />
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px' }}>
            <span style={{ fontSize: '1.65rem', fontWeight: 700, color: '#fb7185', fontFamily: 'var(--font-mono)' }}>
              {stats.failed}
            </span>
            <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>lượt</span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
            Cần kiểm tra log chi tiết
          </div>
        </div>
      </div>

      {/* 3. Filter Toolbar & Search */}
      <div
        className="glass-panel"
        style={{
          position: 'relative',
          zIndex: 30,
          padding: '14px 18px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '14px',
        }}
      >
        {/* Status Segment Tabs */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {[
            { key: '', label: 'Tất cả', count: stats.total },
            { key: 'RUNNING', label: 'Đang chạy', count: stats.running },
            { key: 'SUCCESS', label: 'Thành công', count: stats.success },
            { key: 'FAILED', label: 'Gặp lỗi', count: stats.failed },
          ].map((tab) => {
            const isActive = statusFilter === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                className={`btn ${isActive ? 'btn-primary' : 'btn-secondary'}`}
                style={{
                  fontSize: '0.78rem',
                  padding: '6px 12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
                onClick={() => {
                  setStatusFilter(tab.key);
                  setPage(1);
                }}
              >
                <span>{tab.label}</span>
                <span
                  style={{
                    fontSize: '0.68rem',
                    padding: '1px 6px',
                    borderRadius: '8px',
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

        {/* Search & Domain Filter */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          {/* Domain Filter Dropdown */}
          <DomainFilterDropdown
            domains={['ALL', ...availableDomains]}
            selectedDomain={domainFilter || 'ALL'}
            onSelectDomain={(dom) => {
              setDomainFilter(dom === 'ALL' ? '' : dom);
              setPage(1);
            }}
            label="Phân vùng"
          />

          {/* Search Input with instant debounce */}
          <div style={{ position: 'relative', width: '280px' }}>
            <Search
              size={15}
              style={{
                position: 'absolute',
                left: '11px',
                top: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--text-muted)',
              }}
            />
            <input
              type="text"
              className="input-control"
              placeholder="Tìm theo Workflow ID, Blueprint..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ paddingLeft: '34px', paddingRight: searchQuery ? '30px' : '10px', height: '36px', fontSize: '0.82rem' }}
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                style={{
                  position: 'absolute',
                  right: '8px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--text-muted)',
                  cursor: 'pointer',
                  padding: '2px',
                }}
              >
                <X size={13} />
              </button>
            )}
          </div>

          {(searchQuery || statusFilter || domainFilter) && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClearFilters}
              style={{ padding: '6px 10px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '4px' }}
              title="Đặt lại toàn bộ bộ lọc"
            >
              <X size={14} />
              <span>Xóa lọc</span>
            </button>
          )}
        </div>
      </div>

      {/* 4. Master Table Panel */}
      <div className="glass-panel" style={{ position: 'relative', zIndex: 1, overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
          <thead>
            <tr
              style={{
                borderBottom: '1px solid var(--border-subtle)',
                background: 'rgba(255, 255, 255, 0.02)',
                color: 'var(--text-muted)',
                fontSize: '0.74rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
              }}
            >
              <th style={{ padding: '13px 18px', width: '280px' }}>Workflow ID / Phiên Chạy</th>
              <th style={{ padding: '13px 18px' }}>Kịch Bản (Blueprint)</th>
              <th style={{ padding: '13px 18px', width: '130px' }}>Trạng Thái</th>
              <th style={{ padding: '13px 18px', width: '140px' }}>Thời Gian</th>
              <th style={{ padding: '13px 18px', width: '150px' }}>Bắt Đầu Lúc</th>
              <th style={{ padding: '13px 18px', textAlign: 'right', width: '110px' }}>Thao Tác</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} style={{ padding: '50px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '10px' }}>
                    <RefreshCw size={24} className="animate-spin" color="var(--accent-indigo)" />
                    <span style={{ fontSize: '0.85rem' }}>Đang nạp dữ liệu...</span>
                  </div>
                </td>
              </tr>
            ) : runs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '50px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                    <Activity size={32} style={{ opacity: 0.3 }} />
                    <span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>Không tìm thấy lượt chạy nào</span>
                    <span style={{ fontSize: '0.78rem' }}>
                      {searchQuery || statusFilter || domainFilter
                        ? 'Thử điều chỉnh hoặc xóa bớt tiêu chí lọc tìm kiếm.'
                        : 'Chưa có phiên thực thi nào được kích hoạt.'}
                    </span>
                    {(searchQuery || statusFilter || domainFilter) && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={handleClearFilters}
                        style={{ marginTop: '6px', fontSize: '0.78rem', padding: '5px 12px' }}
                      >
                        Đặt lại bộ lọc
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              runs.map((run) => {
                const bp = parseBlueprint(run.blueprint_id);
                const badgeStyle = getDomainBadgeStyle(bp.domain);
                const isRunning = run.status === 'RUNNING' || run.status === 'PENDING';

                return (
                  <tr
                    key={run.id}
                    onClick={() => navigate(`/executions/${run.id}`)}
                    style={{
                      borderBottom: '1px solid var(--border-subtle)',
                      background: 'transparent',
                      cursor: 'pointer',
                      transition: 'background 0.15s ease',
                    }}
                    onMouseEnter={(e) => {
                      (e.currentTarget as HTMLElement).style.background = 'rgba(255, 255, 255, 0.035)';
                    }}
                    onMouseLeave={(e) => {
                      (e.currentTarget as HTMLElement).style.background = 'transparent';
                    }}
                  >
                    {/* 1. Workflow ID & Run Name */}
                    <td style={{ padding: '13px 18px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span
                          style={{
                            width: '7px',
                            height: '7px',
                            borderRadius: '50%',
                            background:
                              run.status === 'SUCCESS'
                                ? '#34d399'
                                : isRunning
                                ? '#38bdf8'
                                : '#fb7185',
                            boxShadow: isRunning ? '0 0 8px #38bdf8' : 'none',
                          }}
                        />
                        <code
                          style={{
                            fontSize: '0.8rem',
                            color: 'var(--text-primary)',
                            fontWeight: 600,
                            fontFamily: 'var(--font-mono)',
                          }}
                          title={run.workflow_id}
                        >
                          {run.workflow_id.length > 28
                            ? `${run.workflow_id.slice(0, 26)}...`
                            : run.workflow_id}
                        </code>
                        <button
                          type="button"
                          onClick={(e) => handleCopy(run.workflow_id, e)}
                          style={{
                            background: 'transparent',
                            border: 'none',
                            cursor: 'pointer',
                            color: copiedId === run.workflow_id ? '#34d399' : 'var(--text-muted)',
                            padding: '2px',
                            display: 'flex',
                            alignItems: 'center',
                          }}
                          title="Sao chép Workflow ID"
                        >
                          {copiedId === run.workflow_id ? <Check size={12} /> : <Copy size={12} />}
                        </button>
                      </div>

                      {run.run_name && (
                        <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: '2px', paddingLeft: '15px' }}>
                          {run.run_name}
                        </div>
                      )}

                      {run.is_fallback && (
                        <div style={{ marginTop: '3px', paddingLeft: '15px' }}>
                          <span
                            style={{
                              fontSize: '0.68rem',
                              padding: '1px 5px',
                              borderRadius: '3px',
                              background: 'rgba(245, 158, 11, 0.12)',
                              color: '#fbbf24',
                              border: '1px solid rgba(245, 158, 11, 0.25)',
                            }}
                          >
                            Fallback
                          </span>
                        </div>
                      )}
                    </td>

                    {/* 2. Blueprint */}
                    <td style={{ padding: '13px 18px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
                        <span
                          style={{
                            fontSize: '0.68rem',
                            padding: '1px 6px',
                            borderRadius: '4px',
                            background: badgeStyle.bg,
                            color: badgeStyle.color,
                            border: `1px solid ${badgeStyle.border}`,
                            fontWeight: 700,
                            textTransform: 'uppercase',
                          }}
                        >
                          {bp.domain}
                        </span>
                        <span style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '0.82rem' }}>
                          {bp.name}
                        </span>
                      </div>
                    </td>

                    {/* 3. Status Badge */}
                    <td style={{ padding: '13px 18px' }}>
                      <StatusBadge status={run.status} />
                    </td>

                    {/* 4. Duration */}
                    <td style={{ padding: '13px 18px' }}>
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '6px',
                          fontSize: '0.8rem',
                          color: 'var(--text-secondary)',
                          fontFamily: 'var(--font-mono)',
                        }}
                      >
                        <Clock size={12} color="var(--text-muted)" />
                        <span>{formatDuration(run.total_duration_ms)}</span>
                      </div>
                    </td>

                    {/* 5. Started At */}
                    <td style={{ padding: '13px 18px' }}>
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-primary)' }}>
                        {formatRelativeTime(run.started_at)}
                      </div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                        {new Date(run.started_at).toLocaleTimeString('vi-VN')}
                      </div>
                    </td>

                    {/* 6. Actions */}
                    <td style={{ padding: '13px 18px', textAlign: 'right' }}>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{
                          padding: '5px 10px',
                          fontSize: '0.74rem',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '5px',
                        }}
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/executions/${run.id}`);
                        }}
                      >
                        <span>Chi Tiết</span>
                        <ArrowRight size={12} />
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* 5. Footer & Pagination Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '12px',
          padding: '4px 2px',
        }}
      >
        {/* Total counter & Page size selector */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
          <span>
            Hiển thị{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              {total > 0 ? (page - 1) * pageSize + 1 : 0}
            </strong>{' '}
            -{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              {Math.min(page * pageSize, total)}
            </strong>{' '}
            trong tổng số{' '}
            <strong style={{ color: 'var(--text-primary)' }}>{total}</strong> lượt chạy
          </span>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span>Số dòng:</span>
            <select
              className="input-control"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              style={{ height: '28px', padding: '0 6px', fontSize: '0.75rem' }}
            >
              <option value={10}>10</option>
              <option value={20}>20</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>
        </div>

        {/* Pagination buttons */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              style={{ padding: '5px 10px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '4px' }}
            >
              <ChevronLeft size={14} />
              <span>Trước</span>
            </button>

            <span
              style={{
                fontSize: '0.8rem',
                color: 'var(--text-secondary)',
                padding: '0 8px',
                fontFamily: 'var(--font-mono)',
              }}
            >
              {page} / {totalPages}
            </span>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              style={{ padding: '5px 10px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '4px' }}
            >
              <span>Sau</span>
              <ChevronRight size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
