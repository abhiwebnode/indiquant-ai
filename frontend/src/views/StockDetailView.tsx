import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Plus } from 'lucide-react';
import { apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card, QualityBadge } from '../components/Badges';

export const StockDetailView: React.FC<{ symbol: string; onSymbolChange: (s: string) => void }> = ({
  symbol,
  onSymbolChange,
}) => {
  const [detail, setDetail] = useState<any>(null);
  const [timeframe, setTimeframe] = useState('1d');
  const [chartData, setChartData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [searchInput, setSearchInput] = useState(symbol);

  useEffect(() => {
    setSearchInput(symbol);
    setLoading(true);
    apiGet<any>(`/api/stocks/${encodeURIComponent(symbol)}`)
      .then((res) => {
        setDetail(res);
        setChartData({ provenance: res.provenance, technicals: res.daily_technicals });
      })
      .finally(() => setLoading(false));
  }, [symbol]);

  const loadTf = async (tf: string) => {
    setTimeframe(tf);
    const res = await apiGet<any>(`/api/stocks/${encodeURIComponent(symbol)}/chart?timeframe=${tf}`);
    setChartData(res);
  };

  const addWatch = async () => {
    await apiPost('/api/watchlist', { symbol: detail?.meta?.symbol || symbol, notes: 'Added from Stock Detail' });
    alert(`Added ${detail?.meta?.symbol || symbol} to Watchlist.`);
  };

  if (loading || !detail) {
    return <div className="text-sm text-slate-400 p-8 text-center">Loading multi-timeframe & fundamental analysis for {symbol}...</div>;
  }

  const { meta, multi_timeframe, fundamentals, recommendations, news } = detail;
  const tech = chartData?.technicals || detail.daily_technicals;
  const series = tech?.series || [];
  const ind = tech?.indicators || {};

  return (
    <div className="space-y-4">
      {/* Header Bar */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-lg font-bold text-white">{meta.symbol}</h2>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">{meta.exchange}</span>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">{meta.sector}</span>
              {meta.fo_eligible && <span className="text-xs px-2 py-0.5 rounded bg-purple-500/20 text-purple-300">F&O Lot: {meta.lot_size}</span>}
              <QualityBadge quality={chartData?.provenance?.quality || detail.provenance.quality} />
            </div>
            <div className="text-xs text-slate-400 mt-1">
              {meta.name} · Source: {chartData?.provenance?.source} · Market Time: {chartData?.provenance?.market_timestamp || 'N/A'}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (searchInput.trim()) onSymbolChange(searchInput.trim());
              }}
              className="flex gap-1.5"
            >
              <input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Switch symbol (e.g. INFY.NS)"
                className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100 w-44"
              />
              <button type="submit" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold cursor-pointer">
                Load
              </button>
            </form>
            <button
              onClick={addWatch}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Watchlist
            </button>
          </div>
        </div>
      </Card>

      {/* Price & Multi-Timeframe Chart */}
      <Card
        title={`Price Action & Technical Overlays (${timeframe})`}
        subtitle={`Close: ${fmtInr(tech?.last_close)} (${tech?.change_pct >= 0 ? '+' : ''}${tech?.change_pct}%) · Breakout: ${tech?.breakout_status} · Patterns: ${(tech?.candlestick_patterns || []).join(', ') || 'None'}`}
        right={
          <div className="flex rounded-lg bg-slate-900 p-1 border border-slate-800">
            {['5m', '15m', '30m', '1h', '1d', '1wk', '1mo'].map((tf) => (
              <button
                key={tf}
                onClick={() => loadTf(tf)}
                className={`px-2 py-1 rounded text-xs font-mono-num cursor-pointer ${
                  timeframe === tf ? 'bg-emerald-600 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
        }
      >
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={series}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={24} />
              <YAxis domain={['auto', 'auto']} tick={{ fill: '#94a3b8', fontSize: 11 }} width={70} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Line type="monotone" dataKey="close" stroke="#10b981" strokeWidth={2} dot={false} name="Close" />
              <Line type="monotone" dataKey="ema20" stroke="#38bdf8" strokeWidth={1.3} dot={false} name="EMA 20" />
              <Line type="monotone" dataKey="ema50" stroke="#f59e0b" strokeWidth={1.3} dot={false} name="EMA 50" />
              <Line type="monotone" dataKey="supertrend" stroke="#a855f7" strokeWidth={1.2} strokeDasharray="3 3" dot={false} name="Supertrend" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        <div className="h-28 w-full mt-2">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={series}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="date" hide />
              <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 10 }} width={70} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Bar dataKey="rsi" fill="#38bdf8" name="RSI(14)" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Multi-Timeframe Matrix + Technical Indicators + Fundamental Scorecard */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card title="Technical Indicator Matrix" subtitle={`Score: ${tech?.technical_score}/100 (${tech?.trend})`}>
          <div className="grid grid-cols-2 gap-2 text-xs font-mono-num">
            {[
              ['RSI (14)', ind.rsi_14],
              ['MACD / Sig', `${ind.macd} / ${ind.macd_signal}`],
              ['ADX (14)', `${ind.adx_14} (+${ind.plus_di}/-${ind.minus_di})`],
              ['Supertrend', `${ind.supertrend} (${ind.supertrend_dir})`],
              ['VWAP (20)', fmtInr(ind.vwap)],
              ['ATR (14)', `${fmtInr(ind.atr_14)} (${ind.atr_pct}%)`],
              ['EMA 20 / 50', `${fmtInr(ind.ema_20)} / ${fmtInr(ind.ema_50)}`],
              ['EMA 200', fmtInr(ind.ema_200)],
              ['Bollinger', `${fmtInr(ind.bb_lower)} – ${fmtInr(ind.bb_upper)}`],
              ['Vol / OBV', `${ind.volume_ratio}x · ${ind.obv_trend}`],
              ['Supports', (tech?.support_resistance?.supports || []).join(', ')],
              ['Resistances', (tech?.support_resistance?.resistances || []).join(', ')],
              ['Fib 38.2/61.8', `${tech?.fibonacci?.fib_382} / ${tech?.fibonacci?.fib_618}`],
              ['RS vs Nifty', `${tech?.relative_strength_vs_nifty_pct ?? '—'}%`],
            ].map(([k, v]) => (
              <div key={String(k)} className="p-2 rounded bg-slate-900/70 border border-slate-800/70">
                <div className="text-[10px] text-slate-400">{k}</div>
                <div className="text-slate-100 font-semibold truncate">{String(v ?? '—')}</div>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Multi-Timeframe Alignment" subtitle="15m / Daily / Weekly / Monthly confluence">
          <div className="space-y-2 mb-4">
            {Object.entries(multi_timeframe || {}).map(([tf, info]: any) => (
              <div key={tf} className="flex items-center justify-between p-2 rounded bg-slate-900/70 border border-slate-800/70 text-xs">
                <span className="font-mono-num font-semibold text-slate-200">{tf}</span>
                <span className="text-slate-300">{info.trend || 'UNAVAILABLE'}</span>
                <span className="font-mono-num text-sky-300">Score: {info.score ?? '—'}</span>
                <QualityBadge quality={info.quality} />
              </div>
            ))}
          </div>
          <div className="text-xs font-semibold text-slate-300 mb-1.5">Recent News Headlines</div>
          <div className="space-y-1.5 text-xs">
            {(news || []).length === 0 ? (
              <div className="text-slate-500">No recent news headlines returned by free feed.</div>
            ) : (
              news.slice(0, 4).map((n: any, idx: number) => (
                <a
                  key={idx}
                  href={n.url || '#'}
                  target="_blank"
                  rel="noreferrer"
                  className="block p-2 rounded bg-slate-900/50 hover:bg-slate-800/60 text-slate-300"
                >
                  <div className="line-clamp-2">{n.title}</div>
                  <div className="text-[10px] text-slate-500 mt-0.5">{n.publisher}</div>
                </a>
              ))
            )}
          </div>
        </Card>

        <Card
          title="Fundamental Strength & Valuation"
          subtitle={`Score: ${fundamentals?.fundamental_score ?? '—'}/100 · ${fundamentals?.financial_health} · ${fundamentals?.valuation_status}`}
        >
          <div className="grid grid-cols-2 gap-2 text-xs font-mono-num mb-3">
            {[
              ['P/E Ratio', fundamentals?.metrics?.pe_ratio],
              ['P/B Ratio', fundamentals?.metrics?.pb_ratio],
              ['EPS (TTM)', fundamentals?.metrics?.eps],
              ['ROE %', fundamentals?.metrics?.roe_pct !== null ? `${fundamentals?.metrics?.roe_pct}%` : null],
              ['Est. ROCE %', fundamentals?.metrics?.roce_pct !== null ? `${fundamentals?.metrics?.roce_pct}%` : null],
              ['Debt/Equity', fundamentals?.metrics?.debt_to_equity],
              ['Rev Growth', fundamentals?.metrics?.revenue_growth_pct !== null ? `${fundamentals?.metrics?.revenue_growth_pct}%` : null],
              ['Profit Growth', fundamentals?.metrics?.profit_growth_pct !== null ? `${fundamentals?.metrics?.profit_growth_pct}%` : null],
              ['Insider/Promoter %', fundamentals?.metrics?.promoter_holding_pct !== null ? `${fundamentals?.metrics?.promoter_holding_pct}%` : null],
              ['Promoter Pledge %', 'Unavailable (Free)'],
            ].map(([k, v]) => (
              <div key={String(k)} className="p-2 rounded bg-slate-900/70 border border-slate-800/70">
                <div className="text-[10px] text-slate-400">{k}</div>
                <div className="text-slate-100 font-semibold">{v ?? '—'}</div>
              </div>
            ))}
          </div>
          <div className="text-xs space-y-1">
            {(fundamentals?.red_flags || []).map((f: string, i: number) => (
              <div key={i} className="text-amber-300/90 text-[11px]">• {f}</div>
            ))}
          </div>
        </Card>
      </div>

      {/* 4 Horizon Recommendations */}
      <Card title="AI Multi-Horizon Recommendations" subtitle="Separate Intraday, Swing, Positional & Long-Term trade plans with invalidation">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
          {['INTRADAY', 'SWING', 'POSITIONAL', 'LONG_TERM'].map((h) => {
            const rec = recommendations[h];
            return (
              <div key={h} className="p-3 rounded-lg bg-slate-900/75 border border-slate-800 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-200">{h.replace('_', ' ')}</span>
                  <ActionBadge action={rec.action} />
                </div>
                <div className="font-mono-num space-y-1 text-slate-300">
                  <div className="flex justify-between"><span>Entry:</span><span>{rec.entry_low ? `${fmtInr(rec.entry_low)}–${fmtInr(rec.entry_high)}` : '—'}</span></div>
                  <div className="flex justify-between text-emerald-400"><span>Targets:</span><span>{fmtInr(rec.target_1)} / {fmtInr(rec.target_2)}</span></div>
                  <div className="flex justify-between text-rose-400"><span>Stop-Loss:</span><span>{fmtInr(rec.stop_loss)}</span></div>
                  <div className="flex justify-between"><span>R:R / Conf:</span><span>{rec.risk_reward ?? '—'}x · {rec.confidence}/100</span></div>
                </div>
                <div className="text-[11px] text-slate-400 border-t border-slate-800 pt-1.5">
                  <strong>Invalidation:</strong> {rec.invalidation_conditions?.[0]}
                </div>
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
};
