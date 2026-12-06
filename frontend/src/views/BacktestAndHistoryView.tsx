import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card } from '../components/Badges';

export const BacktestAndHistoryView: React.FC = () => {
  const [tab, setTab] = useState<'BACKTEST' | 'LIVE'>('BACKTEST');
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [strategy, setStrategy] = useState('EMA_RSI_TREND');
  const [timeframe, setTimeframe] = useState('1d');
  const [period, setPeriod] = useState('2y');
  const [segment, setSegment] = useState('delivery');
  const [slippage, setSlippage] = useState(0.05);
  const [btResult, setBtResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [liveData, setLiveData] = useState<any>(null);
  const [running, setRunning] = useState(false);

  const runBt = async () => {
    setRunning(true);
    try {
      const res = await apiPost<any>('/api/backtest', {
        symbol,
        strategy,
        timeframe,
        period,
        segment,
        initial_capital: 100000,
        slippage_pct: slippage,
      });
      setBtResult(res);
      const hist = await apiGet<{ runs: any[] }>('/api/backtest/history');
      setHistory(hist.runs);
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    runBt();
    apiGet('/api/recommendations').then(setLiveData);
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 bg-[#0f1623] p-1.5 rounded-xl border border-slate-800 w-fit">
        <button
          onClick={() => setTab('BACKTEST')}
          className={`px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
            tab === 'BACKTEST' ? 'bg-emerald-600 text-white' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Historical Strategy Backtester (Simulated)
        </button>
        <button
          onClick={() => setTab('LIVE')}
          className={`px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
            tab === 'LIVE' ? 'bg-sky-600 text-white' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Actual Live Recommendation History
        </button>
      </div>

      {tab === 'BACKTEST' ? (
        <div className="space-y-4">
          <Card
            title="Historical Backtesting Engine (Zero Look-Ahead + Indian Taxes & Slippage)"
            subtitle="Strictly separated from live recommendation performance. Executes on next-bar Open with STT, brokerage, exchange fees, stamp duty & 18% GST."
          >
            <div className="flex flex-wrap items-end gap-3 mb-4">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Symbol</label>
                <input value={symbol} onChange={(e) => setSymbol(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-36" />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Strategy</label>
                <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs">
                  <option value="EMA_RSI_TREND">EMA 20/50 + RSI Trend</option>
                  <option value="SUPERTREND_ADX">Supertrend + ADX</option>
                  <option value="BB_BREAKOUT">Bollinger Volume Breakout</option>
                  <option value="RSI_MEAN_REVERSION">RSI Mean Reversion</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Timeframe / Period</label>
                <div className="flex gap-1.5">
                  <select value={timeframe} onChange={(e) => setTimeframe(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs">
                    <option value="1d">1d</option>
                    <option value="1h">1h</option>
                    <option value="1wk">1wk</option>
                  </select>
                  <select value={period} onChange={(e) => setPeriod(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs">
                    <option value="1y">1y</option>
                    <option value="2y">2y</option>
                    <option value="5y">5y</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Segment Cost Model</label>
                <select value={segment} onChange={(e) => setSegment(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs">
                  <option value="delivery">Equity Delivery</option>
                  <option value="intraday">Equity Intraday</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Slippage %</label>
                <input type="number" step="0.01" value={slippage} onChange={(e) => setSlippage(Number(e.target.value))} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs w-20 font-mono-num" />
              </div>
              <button onClick={runBt} disabled={running} className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer">
                {running ? 'Backtesting...' : 'Run Backtest'}
              </button>
            </div>

            {btResult && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5 text-xs font-mono-num">
                  {[
                    ['Total Trades', btResult.metrics.total_recommendations],
                    ['Wins / Losses', `${btResult.metrics.winning_trades} / ${btResult.metrics.losing_trades}`],
                    ['Win Rate', `${btResult.metrics.win_rate_pct}%`],
                    ['Gross Return', `${btResult.metrics.gross_return_pct}%`],
                    ['Net Return (After Tax)', `${btResult.metrics.net_return_pct}%`],
                    ['Taxes & Fees', fmtInr(btResult.metrics.total_tx_costs_inr)],
                    ['Max Drawdown', `-${btResult.metrics.max_drawdown_pct}%`],
                    ['Profit Factor', btResult.metrics.profit_factor ?? '—'],
                  ].map(([k, v]) => (
                    <div key={String(k)} className="p-2.5 rounded-lg bg-slate-900/75 border border-slate-800">
                      <div className="text-[10px] text-slate-400">{k}</div>
                      <div className="font-bold text-slate-100 mt-0.5">{String(v)}</div>
                    </div>
                  ))}
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="h-64 p-3 rounded-xl bg-slate-900/50 border border-slate-800">
                    <div className="text-xs font-semibold text-slate-300 mb-2">Simulated Equity Curve (₹1,00,000 Start)</div>
                    <ResponsiveContainer width="100%" height="90%">
                      <AreaChart data={btResult.equity_curve}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={20} />
                        <YAxis domain={['auto', 'auto']} tick={{ fill: '#94a3b8', fontSize: 10 }} width={65} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                        <Area type="monotone" dataKey="equity" stroke="#10b981" fill="#10b981" fillOpacity={0.18} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="h-64 p-3 rounded-xl bg-slate-900/50 border border-slate-800">
                    <div className="text-xs font-semibold text-slate-300 mb-2">Drawdown %</div>
                    <ResponsiveContainer width="100%" height="90%">
                      <AreaChart data={btResult.equity_curve}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} minTickGap={20} />
                        <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} width={45} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                        <Area type="monotone" dataKey="drawdown_pct" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.2} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono-num">
                    <thead className="text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="py-2">Entry</th>
                        <th className="py-2">Exit</th>
                        <th className="py-2 text-right">Qty</th>
                        <th className="py-2 text-right">Entry ₹</th>
                        <th className="py-2 text-right">Exit ₹</th>
                        <th className="py-2 text-right">Taxes/Fees</th>
                        <th className="py-2 text-right">Net P&L</th>
                        <th className="py-2">Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {(btResult.trades || []).slice().reverse().slice(0, 15).map((t: any, i: number) => (
                        <tr key={i}>
                          <td className="py-2">{t.entry_date}</td>
                          <td className="py-2">{t.exit_date}</td>
                          <td className="py-2 text-right">{t.qty}</td>
                          <td className="py-2 text-right">{fmtInr(t.entry_price)}</td>
                          <td className="py-2 text-right">{fmtInr(t.exit_price)}</td>
                          <td className="py-2 text-right text-slate-400">{fmtInr(t.tx_costs)}</td>
                          <td className={`py-2 text-right font-semibold ${t.net_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                            {fmtInr(t.net_pnl)} ({t.return_pct}%)
                          </td>
                          <td className="py-2 text-slate-300">{t.exit_reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </Card>

          <Card title="Recent Backtest Runs">
            <div className="overflow-x-auto text-xs font-mono-num">
              <table className="w-full text-left">
                <thead className="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-1.5">Symbol</th>
                    <th className="py-1.5">Strategy</th>
                    <th className="py-1.5">TF</th>
                    <th className="py-1.5 text-right">Trades</th>
                    <th className="py-1.5 text-right">Win Rate</th>
                    <th className="py-1.5 text-right">Net Return</th>
                    <th className="py-1.5 text-right">Max DD</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {history.map((h) => (
                    <tr key={h.id}>
                      <td className="py-1.5 text-slate-200">{h.symbol}</td>
                      <td className="py-1.5 text-slate-400">{h.strategy}</td>
                      <td className="py-1.5">{h.timeframe}</td>
                      <td className="py-1.5 text-right">{h.total_trades}</td>
                      <td className="py-1.5 text-right">{h.win_rate}%</td>
                      <td className={`py-1.5 text-right ${h.net_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{h.net_return_pct}%</td>
                      <td className="py-1.5 text-right text-rose-300">-{h.max_drawdown_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      ) : (
        <Card
          title="Actual Live Recommendation Performance Ledger"
          subtitle="Tracks real timestamped recommendations issued by the AI engine (never mixed with backtests)"
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4 text-xs font-mono-num">
            <div className="p-2.5 rounded-lg bg-slate-900/75 border border-slate-800">
              <div className="text-slate-400">Total Live Tracked</div>
              <div className="text-lg font-bold text-white">{liveData?.summary?.total_tracked ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-900/75 border border-slate-800">
              <div className="text-slate-400">Currently Active</div>
              <div className="text-lg font-bold text-sky-400">{liveData?.summary?.active_count ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-900/75 border border-slate-800">
              <div className="text-slate-400">Closed Outcomes</div>
              <div className="text-lg font-bold text-white">{liveData?.summary?.closed_count ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-900/75 border border-slate-800">
              <div className="text-slate-400">Live Win Rate</div>
              <div className="text-lg font-bold text-emerald-400">{liveData?.summary?.live_win_rate_pct ?? '—'}%</div>
            </div>
          </div>

          <div className="overflow-x-auto text-xs">
            <table className="w-full text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2">Issued At</th>
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Horizon</th>
                  <th className="py-2">Action</th>
                  <th className="py-2 text-right">Issue Price</th>
                  <th className="py-2 text-right">Latest Price</th>
                  <th className="py-2 text-right">P&L %</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(liveData?.recommendations || []).map((r: any) => (
                  <tr key={r.id}>
                    <td className="py-2 text-slate-400">{new Date(r.issued_at).toLocaleString('en-IN')}</td>
                    <td className="py-2 font-semibold text-slate-100">{r.symbol}</td>
                    <td className="py-2">{r.horizon}</td>
                    <td className="py-2"><ActionBadge action={r.action} /></td>
                    <td className="py-2 text-right font-mono-num">{fmtInr(r.price_at_issue)}</td>
                    <td className="py-2 text-right font-mono-num">{fmtInr(r.latest_price)}</td>
                    <td className={`py-2 text-right font-mono-num ${r.pnl_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{r.pnl_pct}%</td>
                    <td className="py-2 text-sky-300">{r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
