import React from 'react';
import { RefreshCw, TrendingUp, TrendingDown, ShieldAlert, Activity } from 'lucide-react';
import { ActionBadge, Card, QualityBadge, SentimentBadge } from '../components/Badges';
import { fmtInr } from '../api';

interface DashboardProps {
  data: any;
  loading: boolean;
  onRefreshScan: () => void;
  onSelectStock: (symbol: string) => void;
  onNavigate: (tab: string) => void;
}

// Daily bars carry a midnight timestamp: show just the trading date, not a misleading "12:00 am".
function fmtAsOf(ts: string): string {
  const d = new Date(ts);
  return /T00:00:00/.test(ts)
    ? `${d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })} (daily bar)`
    : d.toLocaleString('en-IN');
}

export const DashboardView: React.FC<DashboardProps> = ({
  data,
  loading,
  onRefreshScan,
  onSelectStock,
  onNavigate,
}) => {
  if (!data) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-400 text-sm">
        Loading Indian market telemetry and running initial universe scan...
      </div>
    );
  }

  const { sentiment, top_opportunities, active_recommendations, clock } = data;

  if (data.warming && !sentiment) {
    return (
      <div className="flex flex-col items-center justify-center h-64 gap-3 text-slate-400 text-sm text-center px-4">
        <RefreshCw className="w-5 h-5 animate-spin text-emerald-400" />
        <div>Preparing today&apos;s market scan…</div>
        <div className="text-xs text-slate-500">First load after the server wakes takes about 20–40 seconds.</div>
      </div>
    );
  }

  const ageMin = data.snapshot_at ? Math.max(0, Math.round((Date.now() - new Date(data.snapshot_at).getTime()) / 60000)) : null;
  const freshness =
    ageMin === null ? '' : `${ageMin < 1 ? 'just now' : ageMin < 60 ? `${ageMin} min ago` : `${Math.round(ageMin / 60)} h ago`}${data.refreshing ? ' · refreshing…' : ''}`;

  return (
    <div className="space-y-5">
      {/* Top Sentiment & Market Clock Banner */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card
          title="AI Market Sentiment (India NSE/BSE)"
          subtitle={`Market data as of ${sentiment?.market_timestamp ? fmtAsOf(sentiment.market_timestamp) : 'latest EOD'}${freshness ? ` · scan ${freshness}` : ''}`}
          right={<SentimentBadge sentiment={sentiment?.sentiment || 'NEUTRAL'} />}
          className="lg:col-span-2"
        >
          <div className="flex flex-wrap items-center gap-6 mb-3">
            <div>
              <div className="text-xs text-slate-400">Composite Score</div>
              <div className="text-2xl font-bold font-mono-num text-white">{sentiment?.score ?? 50} / 100</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">NSE Session</div>
              <div className="text-sm font-semibold text-slate-200">{clock?.session?.replace(/_/g, ' ')}</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Data Feed</div>
              <div className="text-xs text-sky-300">{sentiment?.data_source}</div>
            </div>
            <button
              onClick={onRefreshScan}
              disabled={loading}
              className="ml-auto inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-semibold text-white cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              {loading ? 'Scanning NSE...' : 'Run AI Scan'}
            </button>
          </div>
          <ul className="space-y-1.5 text-xs text-slate-300">
            {(sentiment?.evidence || []).map((ev: string, i: number) => (
              <li key={i} className="flex items-start gap-2">
                <Activity className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                <span>{ev}</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Indices & Volatility" subtitle="Benchmark & India VIX">
          <div className="space-y-2.5">
            {(sentiment?.indices || []).map((idx: any) => {
              const pos = idx.change_1d_pct >= 0;
              return (
                <div key={idx.symbol} className="flex items-center justify-between p-2 rounded-lg bg-slate-900/70 border border-slate-800/70">
                  <div>
                    <div className="text-xs font-semibold text-slate-200">{idx.name}</div>
                    <div className="text-[11px] text-slate-500">{idx.symbol}</div>
                  </div>
                  <div className="text-right font-mono-num">
                    <div className="text-sm font-semibold text-slate-100">{idx.close?.toLocaleString('en-IN')}</div>
                    <div className={`text-xs flex items-center justify-end gap-0.5 ${pos ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {pos ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                      {pos ? '+' : ''}{idx.change_1d_pct}%
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      {/* Sector Performance Heatmap */}
      <Card title="Sectoral Indices Rotation (5-Session & 1-Day)" subtitle="Relative performance across NSE sectoral benchmarks">
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
          {(sentiment?.sectors || []).map((sec: any) => {
            const up = sec.change_5d_pct >= 0;
            return (
              <div
                key={sec.symbol}
                className={`p-2.5 rounded-lg border ${
                  up ? 'bg-emerald-950/30 border-emerald-800/40' : 'bg-rose-950/30 border-rose-800/40'
                }`}
              >
                <div className="text-xs font-semibold text-slate-200 truncate">{sec.name}</div>
                <div className={`text-sm font-bold font-mono-num mt-1 ${up ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {up ? '+' : ''}{sec.change_5d_pct}% <span className="text-[10px] text-slate-400 font-normal">5D</span>
                </div>
                <div className="text-[11px] font-mono-num text-slate-400">
                  1D: {sec.change_1d_pct >= 0 ? '+' : ''}{sec.change_1d_pct}%
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Top Scanned Equity Opportunities + Active Monitored Calls */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <Card
          title="Top AI Scanner Opportunities (Swing)"
          subtitle="Ranked by confidence, signal strength & risk/reward"
          right={
            <button onClick={() => onNavigate('scanner')} className="text-xs text-emerald-400 hover:underline cursor-pointer">
              Open Full Scanner →
            </button>
          }
          className="xl:col-span-2"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 px-2">Verdict</th>
                  <th className="py-2 px-2 text-right">LTP / Close</th>
                  <th className="py-2 px-2 text-right">Target 2</th>
                  <th className="py-2 px-2 text-right">Stop-Loss</th>
                  <th className="py-2 px-2 text-right">R:R</th>
                  <th className="py-2 px-2 text-right">Conf</th>
                  <th className="py-2 pl-2">Quality</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(top_opportunities || []).map((row: any) => (
                  <tr
                    key={row.symbol}
                    onClick={() => onSelectStock(row.symbol)}
                    className="hover:bg-slate-800/40 cursor-pointer transition-colors"
                  >
                    <td className="py-2.5 pr-3">
                      <div className="font-semibold text-slate-100">{row.symbol}</div>
                      <div className="text-[11px] text-slate-400">{row.sector} · {row.cap_tier}</div>
                    </td>
                    <td className="py-2.5 px-2"><ActionBadge action={row.action} /></td>
                    <td className="py-2.5 px-2 text-right font-mono-num">
                      <div>{fmtInr(row.last_close)}</div>
                      <div className={row.change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                        {row.change_pct >= 0 ? '+' : ''}{row.change_pct}%
                      </div>
                    </td>
                    <td className="py-2.5 px-2 text-right font-mono-num text-emerald-300">{fmtInr(row.target_2)}</td>
                    <td className="py-2.5 px-2 text-right font-mono-num text-rose-300">{fmtInr(row.stop_loss)}</td>
                    <td className="py-2.5 px-2 text-right font-mono-num">{row.risk_reward ?? '—'}x</td>
                    <td className="py-2.5 px-2 text-right font-mono-num font-semibold">{row.confidence}/100</td>
                    <td className="py-2.5 pl-2"><QualityBadge quality={row.data_quality} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card
          title="Monitored Live Signals"
          subtitle="Continuous Entry / Target / SL tracking"
          right={
            <button onClick={() => onNavigate('recommendations')} className="text-xs text-emerald-400 hover:underline cursor-pointer">
              View All →
            </button>
          }
        >
          <div className="space-y-2.5">
            {(active_recommendations || []).length === 0 ? (
              <div className="text-xs text-slate-400 py-6 text-center">
                No active BUY/SELL signals persisted yet. Run AI Scan to generate high-conviction setups.
              </div>
            ) : (
              active_recommendations.slice(0, 6).map((r: any) => (
                <div
                  key={r.id}
                  onClick={() => onSelectStock(r.symbol)}
                  className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800 hover:border-slate-700 cursor-pointer"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-white">{r.symbol} · {r.horizon}</span>
                    <ActionBadge action={r.action} />
                  </div>
                  <div className="flex items-center justify-between mt-1.5 text-[11px] font-mono-num text-slate-300">
                    <span>Entry: {fmtInr(r.price_at_issue)}</span>
                    <span className={r.pnl_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                      {r.pnl_pct >= 0 ? '+' : ''}{r.pnl_pct}%
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-sky-400 font-medium">Status: {r.status}</div>
                </div>
              ))
            )}
          </div>
          <div className="mt-4 p-2.5 rounded-lg bg-amber-950/30 border border-amber-800/40 text-[11px] text-amber-200/90 flex gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0 text-amber-400" />
            <span>{data.data_disclaimer}</span>
          </div>
        </Card>
      </div>
    </div>
  );
};
