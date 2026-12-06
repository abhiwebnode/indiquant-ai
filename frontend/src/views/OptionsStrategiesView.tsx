import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  CartesianGrid,
} from 'recharts';
import { ShieldCheck } from 'lucide-react';
import { apiPost, fmtInr } from '../api';
import { Card } from '../components/Badges';

const STRATEGIES = [
  { id: 'BULL_CALL_SPREAD', label: 'Bull Call Spread' },
  { id: 'BEAR_PUT_SPREAD', label: 'Bear Put Spread' },
  { id: 'BULL_PUT_SPREAD', label: 'Bull Put Spread' },
  { id: 'BEAR_CALL_SPREAD', label: 'Bear Call Spread' },
  { id: 'IRON_CONDOR', label: 'Iron Condor' },
];

export const OptionsStrategiesView: React.FC = () => {
  const [underlying, setUnderlying] = useState('^NSEI');
  const [strategyType, setStrategyType] = useState('BULL_CALL_SPREAD');
  const [dteDays, setDteDays] = useState(14);
  const [ivPct, setIvPct] = useState(14.5);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const simulate = async () => {
    setLoading(true);
    try {
      const res = await apiPost<any>('/api/options/strategy', {
        underlying,
        strategy_type: strategyType,
        dte_days: dteDays,
        iv_pct: ivPct,
      });
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    simulate();
  }, [strategyType, underlying]);

  return (
    <div className="space-y-4">
      <Card
        title="Defined-Risk Options Strategy Builder & Payoff Simulator"
        subtitle="Prioritises defined-risk spreads using Black-Scholes-Merton Greeks and live/EOD spot prices"
      >
        <div className="flex flex-wrap items-end gap-3 mb-4">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Underlying</label>
            <select
              value={underlying}
              onChange={(e) => setUnderlying(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="^NSEI">NIFTY 50 (^NSEI, Lot 75)</option>
              <option value="^NSEBANK">BANK NIFTY (^NSEBANK, Lot 30)</option>
              <option value="RELIANCE.NS">RELIANCE (Lot 250)</option>
              <option value="HDFCBANK.NS">HDFCBANK (Lot 550)</option>
              <option value="TCS.NS">TCS (Lot 175)</option>
              <option value="INFY.NS">INFY (Lot 400)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Defined-Risk Strategy</label>
            <select
              value={strategyType}
              onChange={(e) => setStrategyType(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            >
              {STRATEGIES.map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Days to Expiry</label>
            <input
              type="number"
              value={dteDays}
              onChange={(e) => setDteDays(Number(e.target.value))}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100 w-20 font-mono-num"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Assumed IV %</label>
            <input
              type="number"
              step="0.5"
              value={ivPct}
              onChange={(e) => setIvPct(Number(e.target.value))}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100 w-20 font-mono-num"
            />
          </div>

          <button
            onClick={simulate}
            disabled={loading}
            className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer"
          >
            {loading ? 'Calculating...' : 'Recalculate Payoff'}
          </button>
        </div>

        {result && (
          <div className="space-y-4">
            {/* Upfront Max Loss & Max Profit Banner BEFORE Legs */}
            <div className="p-3.5 rounded-xl bg-slate-900/90 border border-emerald-700/40">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300 mb-2">
                <ShieldCheck className="w-4 h-4" />
                Upfront Risk & Reward Disclosure ({result.strategy_type.replace(/_/g, ' ')} — {result.market_view})
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono-num">
                <div>
                  <div className="text-[10px] text-slate-400">Maximum Loss (1 Lot)</div>
                  <div className="text-base font-bold text-rose-400">{fmtInr(result.risk_summary.max_loss_per_lot)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Maximum Profit (1 Lot)</div>
                  <div className="text-base font-bold text-emerald-400">{fmtInr(result.risk_summary.max_profit_per_lot)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Risk / Reward</div>
                  <div className="text-base font-bold text-white">{result.risk_summary.risk_reward_ratio}x</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Breakeven(s)</div>
                  <div className="text-sm font-semibold text-sky-300">{result.risk_summary.breakevens.join(' / ')}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Net Theta / Day (Lot)</div>
                  <div className="text-sm font-semibold text-slate-200">{fmtInr(result.net_greeks.theta_per_day_lot)}</div>
                </div>
              </div>
              <p className="text-xs text-slate-300 mt-2">{result.rationale}</p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              <div className="lg:col-span-2 h-72 bg-slate-900/50 rounded-xl p-3 border border-slate-800">
                <div className="text-xs font-semibold text-slate-300 mb-2">
                  Expiry Payoff Curve (₹ per Lot of {result.lot_size} · Spot {fmtInr(result.spot_price)})
                </div>
                <ResponsiveContainer width="100%" height="90%">
                  <AreaChart data={result.payoff_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="spot_at_expiry" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <ReferenceLine y={0} stroke="#64748b" strokeDasharray="3 3" />
                    <Area type="monotone" dataKey="pnl_per_lot" stroke="#10b981" fill="#10b981" fillOpacity={0.18} name="Expiry P&L (₹)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-300">Strategy Legs (Theoretical BS Premiums)</div>
                {result.legs.map((leg: any, idx: number) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800 text-xs font-mono-num flex items-center justify-between">
                    <div>
                      <span className={leg.side === 'BUY' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                        {leg.side}
                      </span>{' '}
                      <span className="text-white">{leg.strike} {leg.option_type}</span>
                      <div className="text-[10px] text-slate-400">Δ {leg.delta} · Θ {leg.theta}</div>
                    </div>
                    <div className="text-right font-semibold text-slate-100">{fmtInr(leg.premium)}</div>
                  </div>
                ))}
                <div className="text-[11px] text-slate-500 pt-1">{result.pricing_note}</div>
              </div>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
