import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  ScanSearch,
  Sparkles,
  TrendingUp,
  Layers,
  ShieldCheck,
  LineChart,
  Bookmark,
  Briefcase,
  Bell,
  History,
  Settings,
} from 'lucide-react';
import { apiGet, apiPost } from './api';
import { DashboardView } from './views/DashboardView';
import { ScannerView } from './views/ScannerView';
import { RecommendationsView } from './views/RecommendationsView';
import { FuturesView } from './views/FuturesView';
import { OptionsView } from './views/OptionsView';
import { OptionsStrategiesView } from './views/OptionsStrategiesView';
import { StockDetailView } from './views/StockDetailView';
import { WatchlistView } from './views/WatchlistView';
import { PortfolioView } from './views/PortfolioView';
import { AlertsView } from './views/AlertsView';
import { BacktestAndHistoryView } from './views/BacktestAndHistoryView';
import { SettingsView } from './views/SettingsView';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Market Dashboard', icon: LayoutDashboard },
  { id: 'scanner', label: 'AI Stock Scanner', icon: ScanSearch },
  { id: 'recommendations', label: 'Equity Recommendations', icon: Sparkles },
  { id: 'futures', label: 'Futures Scanner', icon: TrendingUp },
  { id: 'options', label: 'Options Scanner', icon: Layers },
  { id: 'strategies', label: 'Options Strategies', icon: ShieldCheck },
  { id: 'stock-detail', label: 'Stock Detail & Analysis', icon: LineChart },
  { id: 'watchlist', label: 'Watchlist', icon: Bookmark },
  { id: 'portfolio', label: 'Portfolio Tracker', icon: Briefcase },
  { id: 'alerts', label: 'AI Alerts', icon: Bell },
  { id: 'backtesting', label: 'History & Backtesting', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE.NS');
  const [dashboardData, setDashboardData] = useState<any>(null);
  const [scanLoading, setScanLoading] = useState(false);

  const loadDashboard = async () => {
    const res = await apiGet<any>('/api/dashboard');
    setDashboardData(res);
  };

  useEffect(() => {
    loadDashboard().catch(() => {});
  }, []);

  const handleRefreshScan = async () => {
    setScanLoading(true);
    try {
      await apiPost('/api/scanner/run?limit=18');
      await loadDashboard();
    } finally {
      setScanLoading(false);
    }
  };

  const openStock = (sym: string) => {
    setSelectedSymbol(sym);
    setActiveTab('stock-detail');
  };

  const unreadCount = dashboardData?.unread_alerts || 0;

  return (
    <div className="min-h-screen flex bg-[#090d16] text-slate-100">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 bg-[#0b111e] border-r border-slate-800/90 flex flex-col">
        <div className="p-4 border-b border-slate-800/80">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 font-bold text-sm">
              IQ
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">IndiQuant AI</div>
              <div className="text-[10px] text-slate-400">NSE / BSE Quant Research</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-2.5 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-emerald-600/20 text-emerald-300 border border-emerald-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/50'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.id === 'alerts' && unreadCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                    {unreadCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800/80 text-[10px] text-slate-500 space-y-1">
          <div className="font-semibold text-amber-400/90">RESEARCH & ANALYSIS ONLY</div>
          <div>No auto-execution. Not SEBI RA/IA registered advice.</div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="h-12 px-5 border-b border-slate-800/80 bg-[#0b111e]/80 flex items-center justify-between text-xs">
          <div className="font-semibold text-slate-200">
            {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
          </div>
          <div className="flex items-center gap-4 text-slate-400 font-mono-num">
            <span>Market: INDIA (NSE/BSE)</span>
            <span className="text-sky-300">Feed: Free Delayed/EOD + CSV</span>
            <span>{dashboardData?.clock?.session?.replace(/_/g, ' ') || 'IST'}</span>
          </div>
        </header>

        <div className="flex-1 p-5 overflow-y-auto">
          {activeTab === 'dashboard' && (
            <DashboardView
              data={dashboardData}
              loading={scanLoading}
              onRefreshScan={handleRefreshScan}
              onSelectStock={openStock}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'scanner' && <ScannerView onSelectStock={openStock} />}
          {activeTab === 'recommendations' && <RecommendationsView onSelectStock={openStock} />}
          {activeTab === 'futures' && <FuturesView />}
          {activeTab === 'options' && <OptionsView />}
          {activeTab === 'strategies' && <OptionsStrategiesView />}
          {activeTab === 'stock-detail' && (
            <StockDetailView symbol={selectedSymbol} onSymbolChange={setSelectedSymbol} />
          )}
          {activeTab === 'watchlist' && <WatchlistView onSelectStock={openStock} />}
          {activeTab === 'portfolio' && <PortfolioView onSelectStock={openStock} />}
          {activeTab === 'alerts' && <AlertsView />}
          {activeTab === 'backtesting' && <BacktestAndHistoryView />}
          {activeTab === 'settings' && <SettingsView />}
        </div>
      </main>
    </div>
  );
}

export default App;
