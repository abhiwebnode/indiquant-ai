import React, { useEffect, useState } from 'react';
import { RefreshCw, AlertTriangle } from 'lucide-react';
import { apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card, QualityBadge } from '../components/Badges';

export const RecommendationsView: React.FC<{ onSelectStock: (symbol: string) => void }> = ({ onSelectStock }) => {
  const [horizon, setHorizon] = useState('SWING');
  const [scanRows, setScanRows] = useState<any[]>([]);
  const [liveRecs, setLiveRecs] = useState<any[]>([]);
  const [monitoring, setMonitoring] = useState(false);

  const load = async () => {
    const [scanRes, recRes] = await Promise.all([
      apiGet<{ results: any[] }>(`/api/scanner/results?horizon=${horizon}`),
      apiGet<{ recommendations: any[] }>(`/api/recommendations?horizon=${horizon}`),
    ]);
    setScanRows(scanRes.results);
    setLiveRecs(recRes.recommendations);
  };

  useEffect(() => {
    load();
  }, [horizon]);

  const checkLifecycle = async () => {
    setMonitoring(true);
    try {
      await apiPost('/api/recommendations/monitor');
      await load();
    } finally {
      setMonitoring(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex rounded-lg bg-[#0f1623] p-1 border border-slate-800">
          {['INTRADAY', 'SWING', 'POSITIONAL', 'LONG_TERM'].map((h) => (
            <button
              key={h}
              onClick={() => setHorizon(h)}
              className={`px-3.5 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                horizon === h ? 'bg-emerald-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {h.replace('_', ' ')}
            </button>
          ))}
        </div>
        <button
          onClick={checkLifecycle}
          disabled={monitoring}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${monitoring ? 'animate-spin' : ''}`} />
          Update Active Target/SL Status
        </button>
      </div>

      {horizon === 'INTRADAY' && (
        <div className="p-3 rounded-xl bg-amber-950/30 border border-amber-700/40 text-xs text-amber-200 flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <strong>Delayed Free Intraday Notice:</strong> Free Yahoo Finance intraday (5m/15m) bars carry ~15-minute lag.
            Intraday setups shown here are for research & pattern validation only; connect a real-time broker/exchange feed before live intraday use.
          </div>
        </div>
      )}

      {/* Horizon Recommendation Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {scanRows.slice(0, 12).map((row) => {
          const rec = row.recommendation;
          return (
            <Card
              key={`${row.symbol}-${horizon}`}
              title={`${row.symbol} — ${row.name}`}
              subtitle={`${row.sector} · Timeframe ${rec.timeframe} · ${rec.holding_period}`}
              right={
                <div className="flex items-center gap-2">
                  <QualityBadge quality={rec.provenance.quality} />
                  <ActionBadge action={rec.action} />
                </div>
              }
            >
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 p-2.5 rounded-lg bg-slate-900/80 border border-slate-800/80 text-xs font-mono-num mb-3">
                <div>
                  <div className="text-[10px] text-slate-400">Entry Range</div>
                  <div className="text-slate-100 font-semibold">
                    {rec.entry_low ? `${fmtInr(rec.entry_low)}–${fmtInr(rec.entry_high)}` : '—'}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">T1 / T2 / T3</div>
                  <div className="text-emerald-400 font-semibold">
                    {fmtInr(rec.target_1)} / {fmtInr(rec.target_2)}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Stop-Loss</div>
                  <div className="text-rose-400 font-semibold">{fmtInr(rec.stop_loss)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Risk/Reward</div>
                  <div className="text-slate-100 font-semibold">{rec.risk_reward ?? '—'}x</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Model Conf*</div>
                  <div className="text-sky-300 font-bold">{rec.confidence}/100</div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <div className="font-semibold text-slate-300 mb-1">Technical & Fundamental Reasoning</div>
                  <ul className="space-y-1 text-slate-400 list-disc pl-4">
                    {[...(rec.technical_reasons || []), ...(rec.fundamental_reasons || [])].slice(0, 4).map((r: string, i: number) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-rose-300 mb-1">Invalidation Conditions</div>
                  <ul className="space-y-1 text-slate-400 list-disc pl-4">
                    {(rec.invalidation_conditions || []).map((inv: string, i: number) => (
                      <li key={i}>{inv}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="flex items-center justify-between mt-3 pt-2.5 border-t border-slate-800/80 text-[11px] text-slate-500">
                <span>Source: {rec.provenance.source} · {rec.confidence_note}</span>
                <button
                  onClick={() => onSelectStock(row.symbol)}
                  className="text-emerald-400 hover:underline font-semibold shrink-0 ml-2 cursor-pointer"
                >
                  Deep Analysis →
                </button>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Persisted Monitored Calls */}
      <Card title={`Tracked ${horizon.replace('_', ' ')} Recommendation Lifecycle`} subtitle="Live status progression (ACTIVE → ENTRY_TRIGGERED → T1/T2/T3 or SL_TRIGGERED)">
        {liveRecs.length === 0 ? (
          <div className="text-xs text-slate-400 py-4">No persisted active signals in this horizon yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Action</th>
                  <th className="py-2">Status</th>
                  <th className="py-2 text-right">Issued At</th>
                  <th className="py-2 text-right">Latest Price</th>
                  <th className="py-2 text-right">P&L %</th>
                  <th className="py-2">Last Event</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {liveRecs.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-800/40">
                    <td className="py-2 font-semibold text-slate-100">{r.symbol}</td>
                    <td className="py-2"><ActionBadge action={r.action} /></td>
                    <td className="py-2 text-sky-300 font-medium">{r.status}</td>
                    <td className="py-2 text-right font-mono-num">{fmtInr(r.price_at_issue)}</td>
                    <td className="py-2 text-right font-mono-num">{fmtInr(r.latest_price)}</td>
                    <td className={`py-2 text-right font-mono-num font-semibold ${r.pnl_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {r.pnl_pct >= 0 ? '+' : ''}{r.pnl_pct}%
                    </td>
                    <td className="py-2 text-slate-400">{r.events?.[0]?.notes || 'Signal issued'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
