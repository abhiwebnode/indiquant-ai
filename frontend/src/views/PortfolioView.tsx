import React, { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost, fmtInr } from '../api';
import { Card } from '../components/Badges';

export const PortfolioView: React.FC<{ onSelectStock: (s: string) => void }> = ({ onSelectStock }) => {
  const [data, setData] = useState<any>(null);
  const [symbol, setSymbol] = useState('');
  const [qty, setQty] = useState('10');
  const [price, setPrice] = useState('');
  const [sl, setSl] = useState('');
  const [target, setTarget] = useState('');
  const [horizon, setHorizon] = useState('SWING');

  const load = async () => {
    const res = await apiGet<any>('/api/portfolio');
    setData(res);
  };

  useEffect(() => {
    load();
  }, []);

  const addPos = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!symbol.trim() || !price) return;
    await apiPost('/api/portfolio', {
      symbol: symbol.trim(),
      horizon,
      quantity: parseInt(qty, 10),
      avg_buy_price: parseFloat(price),
      stop_loss: sl ? parseFloat(sl) : null,
      target_price: target ? parseFloat(target) : null,
    });
    setSymbol('');
    setPrice('');
    setSl('');
    setTarget('');
    await load();
  };

  const remove = async (id: number) => {
    await apiDelete(`/api/portfolio/${id}`);
    await load();
  };

  const sum = data?.summary || {};

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card title="Total Invested Capital">
          <div className="text-2xl font-bold font-mono-num text-white">{fmtInr(sum.total_invested)}</div>
        </Card>
        <Card title="Current Marked Value (EOD/Delayed)">
          <div className="text-2xl font-bold font-mono-num text-white">{fmtInr(sum.current_value)}</div>
        </Card>
        <Card title="Unrealized Research P&L">
          <div className={`text-2xl font-bold font-mono-num ${(sum.total_pnl || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
            {fmtInr(sum.total_pnl)} ({sum.total_pnl_pct ?? 0}%)
          </div>
        </Card>
      </div>

      <Card title="Portfolio Tracker (Manual Research Ledger — No Auto-Execution)" subtitle="Track holdings, stop-loss risk levels & targets">
        <form onSubmit={addPos} className="flex flex-wrap gap-2 mb-4">
          <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="Symbol (e.g. RELIANCE)" className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-40" />
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs">
            <option value="SWING">Swing</option>
            <option value="POSITIONAL">Positional</option>
            <option value="LONG_TERM">Long Term</option>
          </select>
          <input type="number" value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Qty" className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-20 font-mono-num" />
          <input type="number" step="0.05" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Avg Buy ₹" className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-28 font-mono-num" />
          <input type="number" step="0.05" value={sl} onChange={(e) => setSl(e.target.value)} placeholder="Stop-Loss ₹" className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-28 font-mono-num" />
          <input type="number" step="0.05" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target ₹" className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs w-28 font-mono-num" />
          <button type="submit" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer">
            <Plus className="w-3.5 h-3.5" /> Add Position
          </button>
        </form>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2">Symbol</th>
                <th className="py-2">Horizon</th>
                <th className="py-2 text-right">Qty</th>
                <th className="py-2 text-right">Avg Buy</th>
                <th className="py-2 text-right">LTP</th>
                <th className="py-2 text-right">P&L</th>
                <th className="py-2 text-right">SL / Target</th>
                <th className="py-2 text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(data?.positions || []).map((p: any) => (
                <tr key={p.id} className="hover:bg-slate-800/40">
                  <td onClick={() => onSelectStock(p.symbol)} className="py-2.5 font-semibold text-emerald-300 cursor-pointer hover:underline">{p.symbol}</td>
                  <td className="py-2.5 text-slate-400">{p.horizon}</td>
                  <td className="py-2.5 text-right font-mono-num">{p.quantity}</td>
                  <td className="py-2.5 text-right font-mono-num">{fmtInr(p.avg_buy_price)}</td>
                  <td className="py-2.5 text-right font-mono-num">{fmtInr(p.ltp)}</td>
                  <td className={`py-2.5 text-right font-mono-num font-semibold ${p.pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtInr(p.pnl)} ({p.pnl_pct}%)
                  </td>
                  <td className="py-2.5 text-right font-mono-num text-slate-300">
                    {fmtInr(p.stop_loss)} / {fmtInr(p.target_price)}
                  </td>
                  <td className="py-2.5 text-right">
                    <button onClick={() => remove(p.id)} className="text-slate-500 hover:text-rose-400 cursor-pointer">
                      <Trash2 className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
