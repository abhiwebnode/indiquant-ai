import React, { useEffect, useState } from 'react';
import { Upload, ShieldAlert } from 'lucide-react';
import { apiGet, apiPost, fmtInr } from '../api';
import { Card } from '../components/Badges';

const SAMPLE_CHAIN_CSV = `STRIKE,TYPE,LTP,OI,CHG_OI,IV,VOLUME
24400,CE,310,1850000,-120000,14.2,92000
24400,PE,82,4900000,750000,15.1,210000
24500,CE,235,2400000,110000,14.0,145000
24500,PE,118,5600000,980000,14.8,265000
24600,CE,165,3900000,420000,13.9,310000
24600,PE,160,4100000,520000,14.4,295000
24700,CE,108,5400000,890000,14.1,280000
24700,PE,222,2100000,-180000,14.6,120000
24800,CE,64,6200000,1150000,14.5,340000
24800,PE,298,1200000,-90000,15.0,65000`;

export const OptionsView: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [showImporter, setShowImporter] = useState(false);
  const [underlying, setUnderlying] = useState('NIFTY');
  const [spotPrice, setSpotPrice] = useState('24610');
  const [expiry, setExpiry] = useState('12-Dec-2026');
  const [csvText, setCsvText] = useState('');

  const load = async () => {
    const res = await apiGet<any>('/api/options/chain?dte=7');
    setData(res);
  };

  useEffect(() => {
    load();
  }, []);

  const importChain = async () => {
    await apiPost('/api/options/import-csv', {
      csv_text: csvText,
      underlying,
      spot_price: parseFloat(spotPrice),
      expiry,
      source_name: 'User Imported Option Chain Snapshot',
    });
    setShowImporter(false);
    await load();
  };

  return (
    <div className="space-y-4">
      <Card
        title="Options Chain, Max Pain, PCR & Greeks Scanner"
        subtitle="Analyses CE/PE OI, Change in OI, PCR, IV, Black-Scholes Greeks (Delta, Gamma, Theta, Vega) & Expected Move"
        right={
          <button
            onClick={() => setShowImporter(!showImporter)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white cursor-pointer"
          >
            <Upload className="w-3.5 h-3.5" /> Import Option Chain CSV
          </button>
        }
      >
        {showImporter && (
          <div className="mb-4 p-3 rounded-lg bg-slate-900 border border-slate-700 space-y-2.5">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input value={underlying} onChange={(e) => setUnderlying(e.target.value)} className="bg-[#090d16] border border-slate-800 rounded px-2 py-1 w-28" placeholder="NIFTY" />
              <input value={spotPrice} onChange={(e) => setSpotPrice(e.target.value)} className="bg-[#090d16] border border-slate-800 rounded px-2 py-1 w-28" placeholder="Spot" />
              <input value={expiry} onChange={(e) => setExpiry(e.target.value)} className="bg-[#090d16] border border-slate-800 rounded px-2 py-1 w-32" placeholder="Expiry" />
              <button onClick={() => setCsvText(SAMPLE_CHAIN_CSV)} className="ml-auto text-sky-400 hover:underline cursor-pointer">
                Load Format Template (Sample CSV)
              </button>
            </div>
            <textarea
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              rows={5}
              placeholder="STRIKE,TYPE,LTP,OI,CHG_OI,IV,VOLUME"
              className="w-full bg-[#090d16] border border-slate-800 rounded p-2 text-xs font-mono-num text-slate-200"
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setShowImporter(false)} className="px-3 py-1 text-xs text-slate-400 cursor-pointer">Cancel</button>
              <button onClick={importChain} className="px-3 py-1 rounded bg-emerald-600 text-xs font-semibold text-white cursor-pointer">Analyze Option Chain</button>
            </div>
          </div>
        )}

        {!data ? (
          <div className="text-xs text-slate-400 py-6 text-center">Loading…</div>
        ) : data.status === 'PROVIDER_REQUIRED' ? (
          <div className="p-5 rounded-xl bg-amber-950/25 border border-amber-700/40 text-xs text-amber-200 flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <div className="space-y-1.5">
              <div className="font-semibold text-sm text-amber-300">Live NSE Option Chain Provider Not Connected</div>
              <p>{data.message}</p>
              <p className="text-slate-400">
                Use "Import Option Chain CSV" to analyze a real snapshot with full Black-Scholes Greeks & Max Pain, or open "Options Strategies" to model defined-risk spreads using live/EOD spot prices.
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-6 gap-2.5 text-xs font-mono-num">
              {[
                ['Underlying / Spot', `${data.underlying} · ${fmtInr(data.spot_price)}`],
                ['PCR (OI / Vol)', `${data.pcr_oi} / ${data.pcr_volume}`],
                ['Max Pain Strike', data.max_pain],
                ['Put Support Wall', data.put_oi_support],
                ['Call Resistance Wall', data.call_oi_resistance],
                ['Expected 1-SD Move', `±${data.expected_1sd_move} (IV ${data.atm_iv_pct}%)`],
              ].map(([k, v]) => (
                <div key={String(k)} className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800">
                  <div className="text-[10px] text-slate-400">{k}</div>
                  <div className="font-bold text-slate-100 mt-0.5">{String(v ?? '—')}</div>
                </div>
              ))}
            </div>

            {(data.opportunities || []).length > 0 && (
              <div className="p-3 rounded-lg bg-emerald-950/20 border border-emerald-700/40 text-xs space-y-1">
                <div className="font-semibold text-emerald-300">Option Opportunity Detected</div>
                {data.opportunities.map((op: any, i: number) => (
                  <div key={i} className="text-slate-200">
                    <strong>{op.underlying} {op.strike} {op.option_type}</strong> ({op.expiry}) — Entry {fmtInr(op.entry_premium)} | Targets {op.target_premiums.map(fmtInr).join(' / ')} | SL {fmtInr(op.stop_loss_premium)} | R:R {op.risk_reward}x | Conf {op.confidence}/100. {op.reason} <span className="text-amber-300">{op.estimated_margin_note}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-right text-xs font-mono-num">
                <thead className="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2">CE OI (Chg)</th>
                    <th className="py-2">CE Δ / Θ</th>
                    <th className="py-2">CE LTP</th>
                    <th className="py-2 text-center bg-slate-900/60">STRIKE</th>
                    <th className="py-2">PE LTP</th>
                    <th className="py-2">PE Δ / Θ</th>
                    <th className="py-2">PE OI (Chg)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {(data.chain || []).map((row: any) => (
                    <tr key={row.strike} className={row.strike === data.atm_strike ? 'bg-sky-950/25' : ''}>
                      <td className="py-2 text-slate-300">
                        {row.CE ? `${row.CE.oi.toLocaleString('en-IN')} (${row.CE.change_in_oi >= 0 ? '+' : ''}${row.CE.change_in_oi.toLocaleString('en-IN')})` : '—'}
                      </td>
                      <td className="py-2 text-slate-400">
                        {row.CE ? `${row.CE.greeks.delta} / ${row.CE.greeks.theta}` : '—'}
                      </td>
                      <td className="py-2 text-emerald-300 font-semibold">{row.CE ? fmtInr(row.CE.ltp) : '—'}</td>
                      <td className="py-2 text-center font-bold text-white bg-slate-900/60">{row.strike}</td>
                      <td className="py-2 text-rose-300 font-semibold">{row.PE ? fmtInr(row.PE.ltp) : '—'}</td>
                      <td className="py-2 text-slate-400">
                        {row.PE ? `${row.PE.greeks.delta} / ${row.PE.greeks.theta}` : '—'}
                      </td>
                      <td className="py-2 text-slate-300">
                        {row.PE ? `${row.PE.oi.toLocaleString('en-IN')} (${row.PE.change_in_oi >= 0 ? '+' : ''}${row.PE.change_in_oi.toLocaleString('en-IN')})` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
