import React, { useEffect, useState } from 'react';
import { ShieldAlert, Lock, CheckCircle2 } from 'lucide-react';
import { apiGet, apiPut } from '../api';
import { Card } from '../components/Badges';

export const SettingsView: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [limit, setLimit] = useState(18);
  const [apiKeyHint, setApiKeyHint] = useState('');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    apiGet<any>('/api/settings').then((res) => {
      setData(res);
      setLimit(res.settings.default_universe_limit);
    });
  }, []);

  const save = async () => {
    await apiPut('/api/settings', {
      default_universe_limit: limit,
      research_only_mode: true,
      active_market: 'INDIA_NSE',
      broker_api_key_hint: apiKeyHint,
    });
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  return (
    <div className="space-y-4">
      <Card
        title="Data Providers & API Cost Readiness (Zero Paid APIs Active)"
        subtitle="Modular provider slots — free resources active today, paid/exchange feeds disabled until approved"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(data?.providers || []).map((p: any) => (
            <div key={p.id} className="p-3 rounded-xl bg-slate-900/75 border border-slate-800 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-100">{p.name}</span>
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                    p.configured ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-800 text-amber-300'
                  }`}
                >
                  {p.configured ? 'ACTIVE (FREE)' : 'REQUIRES APPROVAL & KEY'}
                </span>
              </div>
              <div className="text-sky-300 font-mono-num">Cost: {p.cost_estimate}</div>
              <div className="text-slate-300">
                <strong>Covers:</strong> {p.capabilities.join(' · ')}
              </div>
              <div className="text-slate-400">
                <strong>Limits:</strong> {p.limitations.join(' · ')}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card title="Scanner & Key Vault Settings" subtitle="Local research-only configuration">
          <div className="space-y-3 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Default Scanner Batch Size (Stocks)</label>
              <input
                type="number"
                min={5}
                max={50}
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 w-32 font-mono-num"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Future Authorized Feed Key (Stored Masked)</label>
              <div className="flex items-center gap-2">
                <Lock className="w-4 h-4 text-slate-500" />
                <input
                  type="password"
                  value={apiKeyHint}
                  onChange={(e) => setApiKeyHint(e.target.value)}
                  placeholder="Optional key placeholder (not sent anywhere)"
                  className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 flex-1"
                />
              </div>
            </div>
            <button onClick={save} className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold cursor-pointer">
              Save Preferences
            </button>
            {saved && <span className="ml-3 text-emerald-400 inline-flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> Saved</span>}
          </div>
        </Card>

        <Card title="SEBI Regulatory & Compliance Checklist" subtitle="Mandatory before public or commercial deployment">
          <div className="space-y-2.5 text-xs text-amber-200/90">
            <div className="p-2.5 rounded-lg bg-amber-950/25 border border-amber-800/40 flex gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{data?.compliance?.sebi_ra_notice}</span>
            </div>
            <div className="p-2.5 rounded-lg bg-amber-950/25 border border-amber-800/40 flex gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{data?.compliance?.sebi_ia_notice}</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300">
              {data?.compliance?.exchange_data_notice} Automated trade execution is permanently disabled in this research build.
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
};
