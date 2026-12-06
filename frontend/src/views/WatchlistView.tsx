import React, { useEffect, useState } from 'react';
import { Trash2, Plus } from 'lucide-react';
import { apiDelete, apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card } from '../components/Badges';

export const WatchlistView: React.FC<{ onSelectStock: (s: string) => void }> = ({ onSelectStock }) => {
  const [items, setItems] = useState<any[]>([]);
  const [symbol, setSymbol] = useState('');
  const [notes, setNotes] = useState('');

  const load = async () => {
    const res = await apiGet<{ items: any[] }>('/api/watchlist');
    setItems(res.items);
  };

  useEffect(() => {
    load();
  }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!symbol.trim()) return;
    await apiPost('/api/watchlist', { symbol: symbol.trim(), notes });
    setSymbol('');
    setNotes('');
    await load();
  };

  const remove = async (sym: string) => {
    await apiDelete(`/api/watchlist/${encodeURIComponent(sym)}`);
    await load();
  };

  return (
    <Card title="Watchlist" subtitle="Track priority NSE/BSE equities and jump directly to multi-timeframe analysis">
      <form onSubmit={add} className="flex flex-wrap gap-2 mb-4">
        <input
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          placeholder="Add NSE/BSE symbol (e.g. TATAMOTORS)"
          className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-100 w-56"
        />
        <input
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Research thesis / notes"
          className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-100 flex-1 min-w-48"
        />
        <button type="submit" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer">
          <Plus className="w-3.5 h-3.5" /> Add
        </button>
      </form>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2">Symbol</th>
              <th className="py-2">Notes</th>
              <th className="py-2 text-right">Last Price</th>
              <th className="py-2 text-right">Change</th>
              <th className="py-2">Swing Signal</th>
              <th className="py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {items.map((it) => (
              <tr key={it.symbol} className="hover:bg-slate-800/40">
                <td onClick={() => onSelectStock(it.symbol)} className="py-2.5 font-semibold text-emerald-300 cursor-pointer hover:underline">
                  {it.symbol}
                </td>
                <td className="py-2.5 text-slate-400">{it.notes || '—'}</td>
                <td className="py-2.5 text-right font-mono-num">{fmtInr(it.last_close)}</td>
                <td className={`py-2.5 text-right font-mono-num ${(it.change_pct || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {it.change_pct !== null && it.change_pct !== undefined ? `${it.change_pct >= 0 ? '+' : ''}${it.change_pct}%` : '—'}
                </td>
                <td className="py-2.5">{it.action ? <ActionBadge action={it.action} /> : '—'}</td>
                <td className="py-2.5 text-right">
                  <button onClick={() => remove(it.symbol)} className="text-slate-500 hover:text-rose-400 cursor-pointer">
                    <Trash2 className="w-3.5 h-3.5 inline" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
};
