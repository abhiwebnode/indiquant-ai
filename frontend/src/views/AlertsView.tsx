import React, { useEffect, useState } from 'react';
import { Bell, Check } from 'lucide-react';
import { apiGet, apiPost, apiPut } from '../api';
import { Card } from '../components/Badges';

export const AlertsView: React.FC = () => {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [prefs, setPrefs] = useState<any>(null);

  const load = async () => {
    const res = await apiGet<{ alerts: any[]; preferences: any }>('/api/alerts');
    setAlerts(res.alerts);
    setPrefs(res.preferences);
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id: number) => {
    await apiPost(`/api/alerts/${id}/read`);
    await load();
  };

  const togglePref = async (key: string) => {
    const next = { ...prefs, [key]: !prefs[key] };
    setPrefs(next);
    await apiPut('/api/alerts/preferences', next);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <Card title="AI Alert Stream" subtitle="Real-time triggers for new BUY/SELL calls, entries, targets, stop-losses & breakouts" className="lg:col-span-2">
        <div className="space-y-2">
          {alerts.length === 0 ? (
            <div className="text-xs text-slate-400 py-6 text-center">No alerts generated yet. Run an AI scan to populate alerts.</div>
          ) : (
            alerts.map((a) => (
              <div
                key={a.id}
                className={`p-3 rounded-lg border flex items-start justify-between gap-3 ${
                  a.is_read ? 'bg-slate-900/40 border-slate-800/60 opacity-70' : 'bg-slate-900/90 border-slate-700'
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <Bell className={`w-4 h-4 mt-0.5 shrink-0 ${a.severity === 'WARNING' ? 'text-rose-400' : a.severity === 'SUCCESS' ? 'text-emerald-400' : 'text-sky-400'}`} />
                  <div>
                    <div className="text-xs font-semibold text-slate-100">{a.title}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{a.message}</div>
                    <div className="text-[10px] text-slate-500 mt-1">{new Date(a.created_at).toLocaleString('en-IN')}</div>
                  </div>
                </div>
                {!a.is_read && (
                  <button onClick={() => markRead(a.id)} className="text-xs text-emerald-400 hover:underline inline-flex items-center gap-1 shrink-0 cursor-pointer">
                    <Check className="w-3 h-3" /> Read
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </Card>

      <Card title="Alert Preferences" subtitle="Customise which market & lifecycle signals trigger alerts">
        {prefs && (
          <div className="space-y-2.5 text-xs">
            {[
              ['new_buy_sell', 'New BUY / SELL Recommendations'],
              ['entry_reached', 'Entry Zone Reached'],
              ['target_achieved', 'Target 1 / 2 / 3 Achieved'],
              ['stop_loss_triggered', 'Stop-Loss Triggered'],
              ['breakout_breakdown', 'Breakout & Breakdown Alerts'],
              ['volume_oi_spike', 'Volume / OI Spike Alerts'],
              ['corporate_announcements', 'Corporate Announcements'],
              ['sentiment_shift', 'Market Sentiment Shift'],
            ].map(([k, label]) => (
              <label key={k} className="flex items-center justify-between p-2 rounded bg-slate-900/60 border border-slate-800 cursor-pointer">
                <span className="text-slate-200">{label}</span>
                <input
                  type="checkbox"
                  checked={!!prefs[k]}
                  onChange={() => togglePref(k)}
                  className="accent-emerald-500 w-4 h-4"
                />
              </label>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
