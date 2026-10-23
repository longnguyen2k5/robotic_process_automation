import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Code2,
  GitPullRequest,
  PlaySquare,
  BookmarkCheck,
  Bot,
  Layers,
  Target,
  Rocket,
  Clock,
} from 'lucide-react';

export const Navbar: React.FC = () => {
  // Danh sách quản lý kịch bản & Inventory
  const scenarioItems = [
    {
      label: 'Blueprints',
      path: '/scenarios/blueprints',
      icon: Layers,
    },
    {
      label: 'Actions',
      path: '/scenarios/actions',
      icon: PlaySquare,
    },
    {
      label: 'Steps',
      path: '/scenarios/steps',
      icon: Code2,
    },
    {
      label: 'Targets',
      path: '/scenarios/targets',
      icon: Target,
    },
    {
      label: 'Launch Configs',
      path: '/scenarios/launch-configs',
      icon: Rocket,
    },
  ];

  // Danh sách vận hành & GitOps
  const opsItems = [
    {
      label: 'Changes',
      path: '/changes',
      icon: BookmarkCheck,
    },
    {
      label: 'Schedules',
      path: '/schedules',
      icon: Clock,
    },
    {
      label: 'PRs',
      path: '/gitops/prs',
      icon: GitPullRequest,
    },
  ];

  return (
    <header className="navbar">
      {/* Brand Header: Logo links to Dashboard */}
      <NavLink
        to="/dashboard"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '12px',
          marginRight: '16px',
          flexShrink: 0,
          textDecoration: 'none',
        }}
      >
        <div style={{
          width: '32px',
          height: '32px',
          borderRadius: '8px',
          background: 'var(--gradient-primary)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: '0 0 16px rgba(99, 102, 241, 0.4)'
        }}>
          <Bot size={18} color="#ffffff" />
        </div>
        <div style={{ fontWeight: 800, fontSize: '1.05rem', letterSpacing: '-0.02em' }} className="gradient-text">
          RPA Orchestrator
        </div>
      </NavLink>

      {/* Nav List: Tất cả các mục hiển thị trực tiếp */}
      <nav style={{ display: 'flex', alignItems: 'center', gap: '6px', flex: 1, overflowX: 'auto', paddingBottom: '2px' }}>
        
        {/* DASHBOARD CHÍNH */}
        <NavLink
          to="/dashboard"
          className="nav-link"
          style={({ isActive }) => ({
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            padding: '6px 12px',
            borderRadius: 'var(--radius-md)',
            color: isActive ? '#ffffff' : 'var(--text-secondary)',
            background: isActive ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
            border: isActive ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
            textDecoration: 'none',
            fontWeight: isActive ? 600 : 500,
            fontSize: '0.82rem',
            transition: 'all 0.15s ease',
            whiteSpace: 'nowrap'
          })}
        >
          <LayoutDashboard size={14} />
          <span>Dashboard</span>
        </NavLink>

        {/* Ngăn cách giữa Dashboard và Scenarios */}
        <div style={{ width: '1px', height: '20px', background: '#334155', margin: '0 4px', flexShrink: 0 }} />

        {/* NHÓM 1: DANH SÁCH SCENARIOS & INVENTORY */}
        {scenarioItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className="nav-link"
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: 'var(--radius-md)',
                color: isActive ? '#ffffff' : 'var(--text-secondary)',
                background: isActive ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
                border: isActive ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
                textDecoration: 'none',
                fontWeight: isActive ? 600 : 500,
                fontSize: '0.82rem',
                transition: 'all 0.15s ease',
                whiteSpace: 'nowrap'
              })}
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}

        {/* Ngăn cách giữa Scenarios và Vận hành */}
        <div style={{ width: '1px', height: '20px', background: '#334155', margin: '0 4px', flexShrink: 0 }} />

        {/* NHÓM 2: VẬN HÀNH & GITOPS */}
        {opsItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className="nav-link"
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: 'var(--radius-md)',
                color: isActive ? '#ffffff' : 'var(--text-secondary)',
                background: isActive ? 'rgba(99, 102, 241, 0.15)' : 'transparent',
                border: isActive ? '1px solid rgba(99, 102, 241, 0.3)' : '1px solid transparent',
                textDecoration: 'none',
                fontWeight: isActive ? 600 : 500,
                fontSize: '0.82rem',
                transition: 'all 0.15s ease',
                whiteSpace: 'nowrap'
              })}
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Footer System Status */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.75rem', color: 'var(--text-secondary)', marginLeft: '16px', flexShrink: 0 }}>
        <span className="dot-pulse" style={{ color: 'var(--accent-emerald)' }}></span>
        <span style={{ whiteSpace: 'nowrap' }}>Temporal & Backend Ready</span>
      </div>
    </header>
  );
};
