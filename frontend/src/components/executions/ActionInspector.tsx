import React, { useState, useRef, useEffect } from 'react';
import {
  Video,
  VideoOff,
  Play,
  Pause,
  RotateCcw,
  Volume2,
  VolumeX,
  Maximize2,
  Download,
  AlertTriangle,
  CheckCircle2,
  Layers,
  FileCode,
  ShieldCheck,
  Clock,
  ExternalLink,
  Copy,
  Check,
  Camera,
  ChevronRight,
  X
} from 'lucide-react';
import { ActionResult, StepResult } from '../../types/execution';
import { ExecutionDataViewer } from './ExecutionDataViewer';

interface ActionInspectorProps {
  action: ActionResult | null;
  allActions?: ActionResult[];
  onSelectAction?: (actionId: string, actionResult?: ActionResult) => void;
}

export const ActionInspector: React.FC<ActionInspectorProps> = ({
  action,
  allActions = [],
  onSelectAction,
}) => {
  const [activeTab, setActiveTab] = useState<'video' | 'screenshot' | 'steps' | 'outputs'>('video');
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [currentTime, setCurrentTime] = useState<number>(0);
  const [duration, setDuration] = useState<number>(0);
  const [playbackRate, setPlaybackRate] = useState<number>(1);
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [copiedError, setCopiedError] = useState<boolean>(false);
  const [lightboxImg, setLightboxImg] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);

  // Reset video playback state when selected action changes
  useEffect(() => {
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    if (videoRef.current) {
      videoRef.current.currentTime = 0;
      videoRef.current.playbackRate = playbackRate;
    }
    // Switch to screenshot or steps if no video but screenshot exists
    if (action && !action.video_url && action.screenshot_url && activeTab === 'video') {
      setActiveTab('screenshot');
    } else if (action && action.video_url && activeTab === 'screenshot') {
      setActiveTab('video');
    }
  }, [action?.id, action?.action_id]);

  if (!action) {
    return (
      <div
        className="glass-panel"
        style={{
          height: '100%',
          minHeight: '600px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '40px',
          color: 'var(--text-muted)',
          textAlign: 'center',
        }}
      >
        <Video size={48} style={{ opacity: 0.3, marginBottom: '16px' }} />
        <h3 style={{ fontSize: '1.1rem', fontWeight: 600, color: '#94a3b8', margin: '0 0 8px 0' }}>
          Chưa Chọn Action Nào
        </h3>
        <p style={{ fontSize: '0.85rem', maxWidth: '360px', margin: 0, lineHeight: 1.5 }}>
          Bấm vào bất kỳ node Action nào trên sơ đồ lưu đồ (Flow) bên trái để xem video ghi hình và chi tiết thực thi tại đây.
        </p>
      </div>
    );
  }

  // Construct streaming URL
  const videoSrc = action.video_url
    ? action.video_url.startsWith('http')
      ? action.video_url
      : `/api/v1/media/videos/${action.video_url.replace(/^\/+/, '')}`
    : null;

  const screenshotSrc = action.screenshot_url
    ? action.screenshot_url.startsWith('http')
      ? action.screenshot_url
      : `/api/v1/media/artifacts/${action.screenshot_url.replace(/^\/+/, '')}`
    : null;

  // Video control handlers
  const handleTogglePlay = () => {
    if (!videoRef.current) return;
    if (videoRef.current.paused) {
      videoRef.current.play();
      setIsPlaying(true);
    } else {
      videoRef.current.pause();
      setIsPlaying(false);
    }
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  };

  const handleLoadedMetadata = () => {
    if (videoRef.current) {
      setDuration(videoRef.current.duration || 0);
      videoRef.current.playbackRate = playbackRate;
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    setCurrentTime(time);
    if (videoRef.current) {
      videoRef.current.currentTime = time;
    }
  };

  const handleSkip = (seconds: number) => {
    if (videoRef.current) {
      const newTime = Math.max(0, Math.min(duration, videoRef.current.currentTime + seconds));
      videoRef.current.currentTime = newTime;
      setCurrentTime(newTime);
    }
  };

  const handleRateChange = (rate: number) => {
    setPlaybackRate(rate);
    if (videoRef.current) {
      videoRef.current.playbackRate = rate;
    }
  };

  const handleToggleMute = () => {
    if (videoRef.current) {
      videoRef.current.muted = !isMuted;
      setIsMuted(!isMuted);
    }
  };

  const handleFullscreen = () => {
    if (videoRef.current) {
      if (videoRef.current.requestFullscreen) {
        videoRef.current.requestFullscreen();
      }
    }
  };

  const handleCopyError = () => {
    if (action.error_message) {
      navigator.clipboard.writeText(action.error_message);
      setCopiedError(true);
      setTimeout(() => setCopiedError(false), 2000);
    }
  };

  const formatTime = (seconds: number) => {
    if (isNaN(seconds)) return '00:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const isSuccess = action.status === 'SUCCESS';
  const isFailed = action.status === 'FAILED';
  const isRunning = action.status === 'RUNNING';

  return (
    <div
      className="glass-panel"
      style={{
        height: '100%',
        minHeight: '600px',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: '12px'
      }}
    >
      {/* 1. Header: Action Info */}
      <div style={{
        padding: '16px 20px',
        borderBottom: '1px solid #1e293b',
        background: 'rgba(15, 23, 42, 0.95)',
        display: 'flex',
        flexDirection: 'column',
        gap: '12px'
      }}>
        {/* Title + Status Row */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <span style={{
              fontSize: '0.8rem',
              fontWeight: 800,
              padding: '2px 8px',
              borderRadius: '6px',
              background: isSuccess
                ? 'rgba(16, 185, 129, 0.2)'
                : isFailed
                ? 'rgba(244, 63, 94, 0.2)'
                : isRunning
                ? 'rgba(56, 189, 248, 0.2)'
                : 'rgba(251, 191, 36, 0.2)',
              color: isSuccess ? '#34d399' : isFailed ? '#fb7185' : isRunning ? '#38bdf8' : '#fbbf24',
              fontFamily: 'var(--font-mono)'
            }}>
              #{action.execution_order || 1}
            </span>
            <h2 style={{ fontSize: '1.15rem', fontWeight: 700, margin: 0, color: '#f8fafc' }}>
              {action.action_name || action.action_id}
            </h2>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {action.has_crossed_commit_point && (
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '3px 8px',
                  borderRadius: '6px',
                  background: 'rgba(99, 102, 241, 0.15)',
                  border: '1px solid rgba(99, 102, 241, 0.3)',
                  color: '#a5b4fc',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}
                title="Action này đã vượt qua Commit Point (không thể rollback tự động)"
              >
                <ShieldCheck size={12} />
                <span>Saga Committed</span>
              </span>
            )}

            <span style={{
              fontSize: '0.72rem',
              padding: '3px 10px',
              borderRadius: '6px',
              fontWeight: 700,
              background: isSuccess
                ? '#065f46'
                : isFailed
                ? '#881337'
                : isRunning
                ? '#075985'
                : '#78350f',
              color: isSuccess ? '#6ee7b7' : isFailed ? '#fca5a5' : isRunning ? '#7dd3fc' : '#fde68a'
            }}>
              {action.status}
            </span>

            <span style={{
              fontSize: '0.75rem',
              color: '#94a3b8',
              display: 'flex',
              alignItems: 'center',
              gap: '4px'
            }}>
              <Clock size={12} /> {(action.duration_ms / 1000).toFixed(2)}s
            </span>
          </div>
        </div>

        {/* Action quick switcher pills if multiple actions */}
        {allActions.length > 1 && (
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            overflowX: 'auto',
            paddingBottom: '2px'
          }}>
            <span style={{ fontSize: '0.72rem', color: '#64748b', whiteSpace: 'nowrap', marginRight: '4px' }}>
              Actions:
            </span>
            {allActions.map((act, idx) => {
              const isCurr = act.id === action.id || act.action_id === action.action_id;
              const actFailed = act.status === 'FAILED';
              return (
                <button
                  key={act.id || idx}
                  onClick={() => onSelectAction?.(act.action_name || act.action_id, act)}
                  style={{
                    padding: '3px 8px',
                    borderRadius: '4px',
                    fontSize: '0.72rem',
                    fontWeight: isCurr ? 700 : 500,
                    border: '1px solid',
                    borderColor: isCurr
                      ? 'var(--accent-indigo)'
                      : actFailed
                      ? 'rgba(244, 63, 94, 0.4)'
                      : '#334155',
                    background: isCurr
                      ? 'rgba(99, 102, 241, 0.2)'
                      : actFailed
                      ? 'rgba(244, 63, 94, 0.1)'
                      : '#0f172a',
                    color: isCurr ? '#c7d2fe' : actFailed ? '#fb7185' : '#94a3b8',
                    cursor: 'pointer',
                    whiteSpace: 'nowrap'
                  }}
                >
                  #{act.execution_order || idx + 1} {act.action_name || act.action_id.split('/').pop()}
                  {actFailed && ' ⚠'}
                </button>
              );
            })}
          </div>
        )}

        {/* Tabs switcher */}
        <div style={{
          display: 'flex',
          borderBottom: '1px solid #1e293b',
          gap: '8px',
          marginTop: '4px'
        }}>
          <button
            onClick={() => setActiveTab('video')}
            style={{
              padding: '8px 14px',
              fontSize: '0.82rem',
              fontWeight: 600,
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'video' ? '2px solid var(--accent-indigo)' : '2px solid transparent',
              color: activeTab === 'video' ? '#f8fafc' : '#64748b',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <Video size={14} color={activeTab === 'video' ? 'var(--accent-indigo)' : undefined} />
            <span>Video Audit</span>
            {action.video_url && (
              <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#10b981' }} />
            )}
          </button>

          <button
            onClick={() => setActiveTab('screenshot')}
            style={{
              padding: '8px 14px',
              fontSize: '0.82rem',
              fontWeight: 600,
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'screenshot' ? '2px solid var(--accent-indigo)' : '2px solid transparent',
              color: activeTab === 'screenshot' ? '#f8fafc' : '#64748b',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <Camera size={14} color={activeTab === 'screenshot' ? 'var(--accent-indigo)' : undefined} />
            <span>Ảnh Chụp</span>
            {action.screenshot_url && (
              <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#38bdf8' }} />
            )}
          </button>

          <button
            onClick={() => setActiveTab('steps')}
            style={{
              padding: '8px 14px',
              fontSize: '0.82rem',
              fontWeight: 600,
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'steps' ? '2px solid var(--accent-indigo)' : '2px solid transparent',
              color: activeTab === 'steps' ? '#f8fafc' : '#64748b',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <Layers size={14} color={activeTab === 'steps' ? 'var(--accent-indigo)' : undefined} />
            <span>Các Bước ({action.step_results?.length || 0})</span>
          </button>

          <button
            onClick={() => setActiveTab('outputs')}
            style={{
              padding: '8px 14px',
              fontSize: '0.82rem',
              fontWeight: 600,
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'outputs' ? '2px solid var(--accent-indigo)' : '2px solid transparent',
              color: activeTab === 'outputs' ? '#f8fafc' : '#64748b',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <FileCode size={14} color={activeTab === 'outputs' ? 'var(--accent-indigo)' : undefined} />
            <span>Dữ Liệu Outputs</span>
          </button>
        </div>
      </div>

      {/* 2. Content Body based on Active Tab */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {/* Error Banner if Action Failed */}
        {isFailed && action.error_message && (
          <div style={{
            padding: '12px 16px',
            borderRadius: '8px',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.35)',
            color: '#fb7185',
            fontSize: '0.85rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 700 }}>
                <AlertTriangle size={16} />
                <span>Lỗi Thực Thi: {action.error_code || 'ERROR'}</span>
                {action.error_type && (
                  <span style={{ fontSize: '0.7rem', padding: '1px 6px', borderRadius: '4px', background: 'rgba(244, 63, 94, 0.25)' }}>
                    {action.error_type}
                  </span>
                )}
              </div>
              <button
                onClick={handleCopyError}
                style={{
                  background: 'rgba(244, 63, 94, 0.2)',
                  border: 'none',
                  borderRadius: '4px',
                  color: '#fff',
                  fontSize: '0.72rem',
                  padding: '3px 8px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}
              >
                {copiedError ? <Check size={12} /> : <Copy size={12} />}
                <span>{copiedError ? 'Đã sao chép' : 'Sao chép lỗi'}</span>
              </button>
            </div>
            <pre style={{
              margin: 0,
              fontSize: '0.8rem',
              whiteSpace: 'pre-wrap',
              wordBreak: 'break-all',
              fontFamily: 'var(--font-mono)',
              lineHeight: 1.4
            }}>
              {action.error_message}
            </pre>
          </div>
        )}

        {/* TAB 1: VIDEO AUDIT */}
        {activeTab === 'video' && (
          <div>
            {videoSrc ? (
              <div style={{
                background: '#020617',
                borderRadius: '10px',
                border: '1px solid #1e293b',
                overflow: 'hidden',
                boxShadow: '0 10px 25px -5px rgba(0, 0, 0, 0.6)'
              }}>
                {/* Video Element */}
                <div style={{ position: 'relative', width: '100%', background: '#000', minHeight: '260px' }}>
                  <video
                    ref={videoRef}
                    src={videoSrc}
                    onTimeUpdate={handleTimeUpdate}
                    onLoadedMetadata={handleLoadedMetadata}
                    onEnded={() => setIsPlaying(false)}
                    onClick={handleTogglePlay}
                    style={{
                      width: '100%',
                      maxHeight: '420px',
                      display: 'block',
                      objectFit: 'contain',
                      cursor: 'pointer'
                    }}
                  />
                  {!isPlaying && (
                    <div
                      onClick={handleTogglePlay}
                      style={{
                        position: 'absolute',
                        top: '50%',
                        left: '50%',
                        transform: 'translate(-50%, -50%)',
                        width: '56px',
                        height: '56px',
                        borderRadius: '50%',
                        background: 'rgba(99, 102, 241, 0.85)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: '#fff',
                        cursor: 'pointer',
                        boxShadow: '0 0 20px rgba(99, 102, 241, 0.5)'
                      }}
                    >
                      <Play size={24} style={{ marginLeft: '3px' }} />
                    </div>
                  )}
                </div>

                {/* Custom Video Controls Bar */}
                <div style={{
                  padding: '12px 16px',
                  background: '#090d16',
                  borderTop: '1px solid #1e293b',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '10px'
                }}>
                  {/* Timeline Scrubber */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <input
                      type="range"
                      min={0}
                      max={duration || 100}
                      step={0.05}
                      value={currentTime}
                      onChange={handleSeek}
                      style={{
                        flex: 1,
                        cursor: 'pointer',
                        accentColor: 'var(--accent-indigo)'
                      }}
                    />
                    <span style={{ fontSize: '0.75rem', color: '#94a3b8', fontFamily: 'var(--font-mono)', minWidth: '85px', textAlign: 'right' }}>
                      {formatTime(currentTime)} / {formatTime(duration)}
                    </span>
                  </div>

                  {/* Buttons Toolbar */}
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      {/* Play/Pause */}
                      <button
                        type="button"
                        onClick={handleTogglePlay}
                        className="btn btn-secondary"
                        style={{ padding: '6px 12px', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '6px' }}
                      >
                        {isPlaying ? <Pause size={14} /> : <Play size={14} />}
                        <span>{isPlaying ? 'Tạm Dừng' : 'Phát'}</span>
                      </button>

                      {/* Skip -2s / +2s */}
                      <button
                        type="button"
                        onClick={() => handleSkip(-2)}
                        className="btn btn-secondary"
                        style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                        title="Tua lại 2 giây"
                      >
                        -2s
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSkip(2)}
                        className="btn btn-secondary"
                        style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                        title="Tua tới 2 giây"
                      >
                        +2s
                      </button>

                      {/* Mute toggle */}
                      <button
                        type="button"
                        onClick={handleToggleMute}
                        className="btn btn-secondary"
                        style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                        title={isMuted ? 'Bật âm thanh' : 'Tắt âm thanh'}
                      >
                        {isMuted ? <VolumeX size={14} color="#fb7185" /> : <Volume2 size={14} />}
                      </button>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      {/* Playback rate selector */}
                      <div style={{ display: 'flex', background: '#0f172a', borderRadius: '6px', padding: '2px', border: '1px solid #1e293b' }}>
                        {[0.5, 1, 1.5, 2].map((rate) => (
                          <button
                            key={rate}
                            type="button"
                            onClick={() => handleRateChange(rate)}
                            style={{
                              padding: '3px 8px',
                              fontSize: '0.72rem',
                              border: 'none',
                              borderRadius: '4px',
                              background: playbackRate === rate ? 'var(--accent-indigo)' : 'transparent',
                              color: playbackRate === rate ? '#fff' : '#64748b',
                              fontWeight: playbackRate === rate ? 700 : 500,
                              cursor: 'pointer'
                            }}
                          >
                            {rate}x
                          </button>
                        ))}
                      </div>

                      {/* Download video */}
                      <a
                        href={videoSrc}
                        download
                        className="btn btn-secondary"
                        style={{ padding: '6px 10px', fontSize: '0.78rem', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '4px' }}
                        title="Tải video về máy (.webm / .mp4)"
                      >
                        <Download size={14} />
                      </a>

                      {/* Fullscreen */}
                      <button
                        type="button"
                        onClick={handleFullscreen}
                        className="btn btn-secondary"
                        style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                        title="Xem toàn màn hình"
                      >
                        <Maximize2 size={14} />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              /* Fallback State: No Video Available */
              <div style={{
                padding: '48px 24px',
                textAlign: 'center',
                background: '#0b1120',
                borderRadius: '10px',
                border: '1px solid #1e293b',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '12px'
              }}>
                <VideoOff size={40} color="#64748b" />
                <div style={{ fontWeight: 600, fontSize: '1rem', color: '#cbd5e1' }}>
                  Không Có Video Ghi Hình Cho Action Này
                </div>
                <p style={{ fontSize: '0.82rem', color: '#64748b', maxWidth: '440px', margin: 0, lineHeight: 1.5 }}>
                  Action này không ghi lại video màn hình (do cấu hình chính sách <code style={{ color: 'var(--accent-cyan)' }}>record_video</code>, kịch bản chạy headless, hoặc Action chưa chạy tới).
                </p>
                {screenshotSrc && (
                  <button
                    type="button"
                    onClick={() => setActiveTab('screenshot')}
                    className="btn btn-secondary"
                    style={{ marginTop: '8px', fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '6px' }}
                  >
                    <Camera size={14} color="#38bdf8" />
                    <span>Xem Ảnh Chụp Màn Hình Thay Thế</span>
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: SCREENSHOT */}
        {activeTab === 'screenshot' && (
          <div>
            {screenshotSrc ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div
                  onClick={() => setLightboxImg(screenshotSrc)}
                  style={{
                    borderRadius: '8px',
                    overflow: 'hidden',
                    border: '1px solid #334155',
                    cursor: 'zoom-in',
                    background: '#000'
                  }}
                  title="Bấm để phóng to ảnh chụp màn hình"
                >
                  <img
                    src={screenshotSrc}
                    alt={`Screenshot ${action.action_name}`}
                    style={{ width: '100%', maxHeight: '450px', objectFit: 'contain', display: 'block' }}
                  />
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
                  <a
                    href={screenshotSrc}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary"
                    style={{ fontSize: '0.78rem', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '4px' }}
                  >
                    <ExternalLink size={13} />
                    <span>Mở Tab Mới</span>
                  </a>
                  <a
                    href={screenshotSrc}
                    download
                    className="btn btn-secondary"
                    style={{ fontSize: '0.78rem', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '4px' }}
                  >
                    <Download size={13} />
                    <span>Tải Ảnh</span>
                  </a>
                </div>
              </div>
            ) : (
              <div style={{ padding: '48px', textAlign: 'center', color: '#64748b' }}>
                Không có ảnh chụp màn hình cho Action này.
              </div>
            )}
          </div>
        )}

        {/* TAB 3: STEPS BREAKDOWN */}
        {activeTab === 'steps' && (
          <div>
            {action.step_results && action.step_results.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {action.step_results.map((sr: StepResult, sIdx: number) => {
                  const srSuccess = sr.status === 'SUCCESS';
                  const srFailed = sr.status === 'FAILED';
                  const srSkipped = sr.status === 'SKIPPED';

                  return (
                    <div
                      key={sr.id || sIdx}
                      style={{
                        padding: '12px 16px',
                        background: '#0b1120',
                        borderRadius: '8px',
                        border: '1px solid',
                        borderColor: srFailed ? 'rgba(244, 63, 94, 0.4)' : '#1e293b'
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span style={{
                            fontSize: '0.75rem',
                            fontWeight: 700,
                            padding: '2px 6px',
                            borderRadius: '4px',
                            background: '#1e293b',
                            color: '#94a3b8'
                          }}>
                            #{sr.step_order || sIdx + 1}
                          </span>
                          <span style={{ fontWeight: 600, fontSize: '0.85rem', color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                            {sr.step_id}
                          </span>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span style={{
                            fontSize: '0.7rem',
                            padding: '2px 8px',
                            borderRadius: '4px',
                            fontWeight: 700,
                            background: srSuccess ? '#065f46' : srFailed ? '#881337' : '#78350f',
                            color: srSuccess ? '#6ee7b7' : srFailed ? '#fca5a5' : '#fde68a'
                          }}>
                            {sr.status}
                          </span>
                          <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                            {sr.duration_ms}ms
                          </span>
                        </div>
                      </div>

                      {/* Error message inside step if failed */}
                      {srFailed && sr.error_message && (
                        <div style={{
                          marginTop: '8px',
                          padding: '8px 12px',
                          background: 'rgba(244, 63, 94, 0.1)',
                          border: '1px solid rgba(244, 63, 94, 0.25)',
                          borderRadius: '6px',
                          fontSize: '0.78rem',
                          color: '#fb7185'
                        }}>
                          <strong>[{sr.error_code || 'ERROR'}]:</strong> {sr.error_message}
                        </div>
                      )}

                      {/* Assigned data if available */}
                      {sr.assigned_data && (
                        <div style={{ marginTop: '6px', fontSize: '0.75rem', color: '#38bdf8' }}>
                          <strong>Dữ liệu gán:</strong> <code style={{ color: '#38bdf8' }}>{JSON.stringify(sr.assigned_data)}</code>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div style={{ padding: '32px', textAlign: 'center', color: '#64748b' }}>
                Không có thông tin chi tiết từng bước (Step results) trong Action này.
              </div>
            )}
          </div>
        )}

        {/* TAB 4: OUTPUTS DATA */}
        {activeTab === 'outputs' && (
          <div>
            {action.outputs && Object.keys(action.outputs).length > 0 ? (
              <ExecutionDataViewer
                data={action.outputs}
                title={`Dữ Liệu Trả Về (Outputs): ${action.action_name}`}
                badge={action.action_id}
                maxHeight="440px"
                variant="emerald"
              />
            ) : (
              <div style={{ padding: '32px', textAlign: 'center', color: '#64748b' }}>
                Action này không xuất ra biến kết quả (Outputs).
              </div>
            )}
          </div>
        )}
      </div>

      {/* Lightbox Modal for Screenshot */}
      {lightboxImg && (
        <div
          onClick={() => setLightboxImg(null)}
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.9)',
            zIndex: 2000,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '24px',
            cursor: 'zoom-out'
          }}
        >
          <button
            onClick={() => setLightboxImg(null)}
            style={{
              position: 'absolute',
              top: '20px',
              right: '20px',
              background: 'rgba(255, 255, 255, 0.1)',
              border: 'none',
              borderRadius: '50%',
              width: '40px',
              height: '40px',
              color: '#fff',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}
          >
            <X size={20} />
          </button>
          <img
            src={lightboxImg}
            alt="Enlarged Screenshot"
            style={{ maxWidth: '95vw', maxHeight: '95vh', objectFit: 'contain', borderRadius: '8px' }}
          />
        </div>
      )}
    </div>
  );
};
