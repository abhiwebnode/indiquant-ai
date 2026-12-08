import React, { useEffect, useState } from 'react';
import { Search, RefreshCw } from 'lucide-react';
import { apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card, QualityBadge } from '../components/Badges';

export const ScannerView: React.FC<{ onSelectStock: (symbol: string) => void }> = ({ onSelectStock }) => {
  const [horizon, setHorizon] = useState('SWING');
  const [actionFilter, setActionFilter] = useState('');
  const [capFilter, setCapFilter] = useState('');
  const [query, setQuery] = useState('');
  const [rows, setRows] = useState<any[]>([]);
  const [scanning, setScanning] = useState(false);
  const [customTicker, setCustomTicker] = useState('');
  const [indexId, setIndexId] = useState('NIFTY50');
  const [indices, setIndices] = useState<{ id: string; label: string; count: number }[]>([]);

  const load = async () => {
    const params = new URLSearchParams({ horizon });
    if (actionFilter) params.set('action', actionFilter);
    if (capFilter) params.set('cap_tier', capFilter);
    if (indexId) params.set('index', indexId);
    const res = await apiGet<{ results: any[] }>(`/api/scanner/results?${params.toString()}`);
    setRows(res.results);
  };

  useEffect(() => {
    load();
  }, [horizon, actionFilter, capFilter, indexId]);

  useEffect(() => {
    apiGet<{ indices: any[] }>('/api/indices')
      .then((r) => {
        setIndices(r.indices);
        if (r.indices.length && !r.indices.some((i) => i.id === 'NIFTY50')) setIndexId(r.indices[0].id);
      })
      .catch(() => {});
  }, []);

  const runFullScan = async () => {
    setScanning(true);
    try {
      await apiPost(`/api/scanner/run?limit=50&index=${encodeURIComponent(indexId)}`);
      await load();
    } finally {
      setScanning(false);
    }
  };

  const filtered = rows.filter(
    (r) =>
      !query ||
      r.symbol.toLowerCase().includes(query.toLowerCase()) ||
      r.name?.toLowerCase().includes(query.toLowerCase()) ||
      r.sector?.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <Card
        title="Automated Indian Stock Scanner"
        subtitle="Scans NSE/BSE equities across multi-timeframe technicals, volume breakouts, fundamentals & relative strength"
        right={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={indexId}
              onChange={(e) => setIndexId(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            >
              {indices.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.label} ({i.count})
                </option>
              ))}
            </select>
            <input
              value={customTicker}
              onChange={(e) => setCustomTicker(e.target.value)}
              placeholder="Analyze any NSE/BSE (e.g. TATAPOWER)"
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100 w-full sm:w-56"
            />
            <button
              onClick={() => customTicker.trim() && onSelectStock(customTicker.trim())}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 cursor-pointer"
            >
              Inspect
            </button>
            <button
              onClick={runFullScan}
              disabled={scanning}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${scanning ? 'animate-spin' : ''}`} />
              {scanning ? 'Scanning…' : 'Scan this index'}
            </button>
          </div>
        }
      >
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <div className="flex rounded-lg bg-slate-900 p-1 border border-slate-800">
            {['INTRADAY', 'SWING', 'POSITIONAL', 'LONG_TERM'].map((h) => (
              <button
                key={h}
                onClick={() => setHorizon(h)}
                className={`px-3 py-1 rounded-md text-xs font-semibold cursor-pointer ${
                  horizon === h ? 'bg-emerald-600 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {h.replace('_', ' ')}
              </button>
            ))}
          </div>

          <select
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="">All Verdicts</option>
            <option value="BUY">BUY</option>
            <option value="SELL">SELL</option>
            <option value="HOLD">HOLD</option>
            <option value="AVOID">AVOID</option>
          </select>

          <select
            value={capFilter}
            onChange={(e) => setCapFilter(e.target.value)}
            className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="">All Market Caps</option>
            <option value="LARGE_CAP">Large Cap</option>
            <option value="MID_CAP">Mid Cap</option>
            <option value="SMALL_CAP">Small Cap</option>
          </select>

          <div className="relative flex-1 min-w-48">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter symbol, company, sector..."
              className="w-full bg-slate-900 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">Stock</th>
                <th className="py-2 px-2">Action</th>
                <th className="py-2 px-2 text-right">Price</th>
                <th className="py-2 px-2 text-right">RSI</th>
                <th className="py-2 px-2 text-right">Vol Ratio</th>
                <th className="py-2 px-2">Breakout</th>
                <th className="py-2 px-2 text-right">Tech / Fund</th>
                <th className="py-2 px-2 text-right">Entry Zone</th>
                <th className="py-2 px-2 text-right">SL / T2</th>
                <th className="py-2 px-2 text-right">Conf</th>
                <th className="py-2 pl-2">Data Quality</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {filtered.map((r) => (
                <tr
                  key={`${r.symbol}-${r.horizon}`}
                  onClick={() => onSelectStock(r.symbol)}
                  className="hover:bg-slate-800/40 cursor-pointer"
                >
                  <td className="py-2.5 pr-3">
                    <div className="font-semibold text-slate-100">{r.symbol}</div>
                    <div className="text-[11px] text-slate-400">{r.name} · {r.sector}</div>
                  </td>
                  <td className="py-2.5 px-2"><ActionBadge action={r.action} /></td>
                  <td className="py-2.5 px-2 text-right font-mono-num">
                    <div>{fmtInr(r.last_close)}</div>
                    <div className={r.change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                      {r.change_pct >= 0 ? '+' : ''}{r.change_pct}%
                    </div>
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono-num">{r.rsi_14}</td>
                  <td className="py-2.5 px-2 text-right font-mono-num">{r.volume_ratio}x</td>
                  <td className="py-2.5 px-2 text-[11px] text-slate-300">{r.breakout_status}</td>
                  <td className="py-2.5 px-2 text-right font-mono-num">
                    <span className="text-sky-300">{r.technical_score}</span> /{' '}
                    <span className="text-purple-300">{r.fundamental_score ?? '—'}</span>
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono-num">
                    {r.entry_low ? `${fmtInr(r.entry_low)}–${fmtInr(r.entry_high)}` : '—'}
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono-num">
                    <span className="text-rose-300">{fmtInr(r.stop_loss)}</span> /{' '}
                    <span className="text-emerald-300">{fmtInr(r.target_2)}</span>
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono-num font-bold">{r.confidence}</td>
                  <td className="py-2.5 pl-2"><QualityBadge quality={r.data_quality} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
