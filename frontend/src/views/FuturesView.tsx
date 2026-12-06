import React, { useEffect, useState } from 'react';
import { Upload, ShieldAlert } from 'lucide-react';
import { apiGet, apiPost, fmtInr } from '../api';
import { ActionBadge, Card } from '../components/Badges';

const SAMPLE_FUTURES_CSV = `INSTRUMENT,SYMBOL,EXPIRY_DT,CLOSE,PREV_CLS,SPOT,OPEN_INT,CHG_IN_OI,CONTRACTS
FUTIDX,NIFTY,26-Dec-2026,24680,24510,24610,12450000,820000,185000
FUTIDX,NIFTY,30-Jan-2027,24810,24640,24610,3200000,240000,24000
FUTSTK,RELIANCE,26-Dec-2026,1348,1336,1341.6,41200000,1950000,42000
FUTSTK,TCS,26-Dec-2026,4420,4465,4410,15800000,620000,18400
FUTSTK,HDFCBANK,26-Dec-2026,1845,1830,1838,89500000,-1200000,31000`;

export const FuturesView: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [csvText, setCsvText] = useState('');
  const [showImporter, setShowImporter] = useState(false);

  const load = async () => {
    const res = await apiGet<any>('/api/futures');
    setData(res);
  };

  useEffect(() => {
    load();
  }, []);

  const importCsv = async () => {
    await apiPost('/api/futures/import-csv', {
      csv_text: csvText,
      source_name: 'User Imported NSE F&O Bhavcopy CSV',
    });
    setShowImporter(false);
    await load();
  };

  return (
    <div className="space-y-4">
      <Card
        title="Futures OI, Basis & Rollover Scanner"
        subtitle="Analyses Spot vs Futures Premium/Discount, Long/Short Buildup, Short Covering, Long Unwinding & Rollover"
        right={
          <button
            onClick={() => setShowImporter(!showImporter)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer"
          >
            <Upload className="w-3.5 h-3.5" /> Import Bhavcopy CSV
          </button>
        }
      >
        {showImporter && (
          <div className="mb-4 p-3 rounded-lg bg-slate-900 border border-slate-700 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-300 font-semibold">Paste NSE F&O Bhavcopy CSV (Official EOD File)</span>
              <button
                onClick={() => setCsvText(SAMPLE_FUTURES_CSV)}
                className="text-sky-400 hover:underline cursor-pointer"
              >
                Load Format Template (Sample CSV)
              </button>
            </div>
            <textarea
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              rows={5}
              placeholder="INSTRUMENT,SYMBOL,EXPIRY_DT,CLOSE,PREV_CLS,SPOT,OPEN_INT,CHG_IN_OI,CONTRACTS"
              className="w-full bg-[#090d16] border border-slate-800 rounded p-2 text-xs font-mono-num text-slate-200"
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setShowImporter(false)} className="px-3 py-1 text-xs text-slate-400 cursor-pointer">
                Cancel
              </button>
              <button onClick={importCsv} className="px-3 py-1 rounded bg-emerald-600 text-xs font-semibold text-white cursor-pointer">
                Parse & Analyze Snapshot
              </button>
            </div>
          </div>
        )}

        {!data ? (
          <div className="text-xs text-slate-400 py-6 text-center">Loading…</div>
        ) : data.status === 'PROVIDER_REQUIRED' ? (
          <div className="p-5 rounded-xl bg-amber-950/25 border border-amber-700/40 text-xs text-amber-200 flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <div className="space-y-1.5">
              <div className="font-semibold text-sm text-amber-300">Authorized F&O Feed or Bhavcopy CSV Required</div>
              <p>{data.message}</p>
              <p className="text-slate-400">
                In accordance with zero-fabrication policy, IndiQuant AI does not invent simulated futures OI or rollover metrics.
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <div className="text-[11px] text-slate-400 mb-2">
              Source: {data?.data_source} · Snapshot Time: {data?.market_timestamp}
            </div>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Expiry</th>
                  <th className="py-2">Buildup</th>
                  <th className="py-2">Signal</th>
                  <th className="py-2 text-right">Spot / Fut</th>
                  <th className="py-2 text-right">Basis</th>
                  <th className="py-2 text-right">OI / Chg OI</th>
                  <th className="py-2 text-right">Rollover %</th>
                  <th className="py-2 text-right">SL / Target 2</th>
                  <th className="py-2 text-right">Liquidity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(data?.contracts || []).map((c: any) => (
                  <tr key={c.symbol} className="hover:bg-slate-800/40">
                    <td className="py-2.5 font-semibold text-slate-100">{c.symbol}</td>
                    <td className="py-2.5 text-slate-400">{c.expiry}</td>
                    <td className="py-2.5 text-sky-300 font-medium">{c.buildup_type}</td>
                    <td className="py-2.5"><ActionBadge action={c.recommendation} /></td>
                    <td className="py-2.5 text-right font-mono-num">{fmtInr(c.spot_price)} / {fmtInr(c.futures_price)}</td>
                    <td className="py-2.5 text-right font-mono-num">{c.basis >= 0 ? '+' : ''}{c.basis} ({c.basis_pct}%)</td>
                    <td className="py-2.5 text-right font-mono-num">
                      {c.open_interest?.toLocaleString('en-IN')} ({c.change_in_oi >= 0 ? '+' : ''}{c.change_in_oi?.toLocaleString('en-IN')})
                    </td>
                    <td className="py-2.5 text-right font-mono-num">{c.rollover_pct}%</td>
                    <td className="py-2.5 text-right font-mono-num">
                      {c.stop_loss ? `${fmtInr(c.stop_loss)} / ${fmtInr(c.target_2)}` : '—'}
                    </td>
                    <td className="py-2.5 text-right text-slate-300">{c.liquidity_status}</td>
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
