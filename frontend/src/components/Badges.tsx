import React from 'react';

export const ActionBadge: React.FC<{ action: string }> = ({ action }) => {
  const styles: Record<string, string> = {
    BUY: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    LONG: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    SELL: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
    SHORT: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
    HOLD: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    AVOID: 'bg-slate-700/60 text-slate-300 border-slate-600/50',
  };
  return (
    <span className={`px-2 py-0.5 text-xs font-semibold rounded border ${styles[action] || styles.AVOID}`}>
      {action}
    </span>
  );
};

export const SentimentBadge: React.FC<{ sentiment: string }> = ({ sentiment }) => {
  const cls =
    sentiment === 'BULLISH'
      ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
      : sentiment === 'BEARISH'
        ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
        : 'bg-amber-500/20 text-amber-300 border-amber-500/40';
  return <span className={`px-2.5 py-1 text-xs font-bold rounded-md border ${cls}`}>{sentiment}</span>;
};

export const QualityBadge: React.FC<{ quality: string }> = ({ quality }) => {
  const cls =
    quality === 'VALID_LIVE' || quality === 'VALID_EOD' || quality === 'CSV_SNAPSHOT'
      ? 'bg-sky-500/15 text-sky-300 border-sky-500/30'
      : quality === 'DELAYED_INTRADAY'
        ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
        : 'bg-rose-500/15 text-rose-300 border-rose-500/30';
  return <span className={`px-2 py-0.5 text-[11px] font-medium rounded border ${cls}`}>{quality}</span>;
};

export const Card: React.FC<{ title?: string; subtitle?: string; right?: React.ReactNode; children: React.ReactNode; className?: string }> = ({
  title,
  subtitle,
  right,
  children,
  className = '',
}) => (
  <div className={`bg-[#0f1623] border border-slate-800/90 rounded-xl p-3 sm:p-4 shadow-sm min-w-0 ${className}`}>
    {(title || right) && (
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2 sm:gap-3 mb-3">
        <div className="min-w-0">
          {title && <h3 className="text-sm font-semibold text-slate-100">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {right && <div className="min-w-0 sm:max-w-[60%]">{right}</div>}
      </div>
    )}
    {children}
  </div>
);
