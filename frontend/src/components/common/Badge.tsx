import React from 'react';

interface BadgeProps {
  status: string;
}

export const StatusBadge: React.FC<BadgeProps> = ({ status }) => {
  const s = status.toUpperCase();

  switch (s) {
    case 'RUNNING':
      return (
        <span className="badge badge-running">
          <span className="dot-pulse"></span>
          RUNNING
        </span>
      );
    case 'SUCCESS':
    case 'SUCCESS_VIA_FALLBACK':
      return (
        <span className="badge badge-success">
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }}></span>
          {s === 'SUCCESS_VIA_FALLBACK' ? 'FALLBACK SUCCESS' : 'SUCCESS'}
        </span>
      );
    case 'FAILED':
    case 'ROLLBACK_FAILED':
      return (
        <span className="badge badge-failed">
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }}></span>
          {s}
        </span>
      );
    case 'ROLLED_BACK':
    case 'REJECTED':
      return (
        <span className="badge badge-rollback">
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }}></span>
          {s}
        </span>
      );
    case 'OPEN':
      return (
        <span className="badge badge-open">
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }}></span>
          OPEN
        </span>
      );
    case 'MERGED':
      return (
        <span className="badge badge-success">
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }}></span>
          MERGED
        </span>
      );
    default:
      return (
        <span className="badge" style={{ background: 'rgba(255,255,255,0.08)', color: 'var(--text-secondary)' }}>
          {status}
        </span>
      );
  }
};
