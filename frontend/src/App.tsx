import React, { useEffect, useRef, useState } from 'react';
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
  Menu,
  X,
  MoreHorizontal,
} from 'lucide-react';
import { apiGet, apiPost } from './api';
import { ErrorBoundary } from './components/ErrorBoundary';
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

const BOTTOM_TABS: Record<string, string> = {
  dashboard: 'Home',
  scanner: 'Scanner',
  recommendations: 'Picks',
  watchlist: 'Watchlist',
  alerts: 'Alerts',
};

export function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE.NS');
  const [dashboardData, setDashboardData] = useState<any>(null);
  const [scanLoading, setScanLoading] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [slowStart, setSlowStart] = useState(false);
  const [loadError, setLoadError] = useState(false);

  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollCount = useRef(0);

  const loadDashboard = async () => {
    const res = await apiGet<any>('/api/dashboard');
    setDashboardData(res);
    setLoadError(false);
    // Server answers instantly with a placeholder/stale snapshot and refreshes in the background:
    // poll until fresh data arrives (stop after ~3 min).
    if (pollRef.current) clearTimeout(pollRef.current);
    if ((res.warming || res.refreshing || res.stale) && pollCount.current < 45) {
      pollCount.current += 1;
      pollRef.current = setTimeout(() => loadDashboard().catch(() => {}), 4000);
    } else {
      pollCount.current = 0;
    }
  };

  useEffect(() => {
    // Free-tier backends sleep when idle; tell the user why the first load is slow.
    const t = setTimeout(() => setSlowStart(true), 6000);
    loadDashboard()
      .catch(() => setLoadError(true))
      .finally(() => clearTimeout(t));
    return () => {
      clearTimeout(t);
      if (pollRef.current) clearTimeout(pollRef.current);
    };
  }, []);

  useEffect(() => {
    // Keep data fresh while the tab is open: re-check every 3 min, and when returning to the tab.
    const tick = () => {
      if (document.visibilityState === 'visible') loadDashboard().catch(() => {});
    };
    const id = setInterval(tick, 180000);
    document.addEventListener('visibilitychange', tick);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange', tick);
    };
  }, []);

  const goTo = (id: string) => {
    setActiveTab(id);
    setMenuOpen(false);
    window.scrollTo({ top: 0 });
  };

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
    <div className="min-h-dvh flex bg-[#090d16] text-slate-100">
      {/* Mobile backdrop */}
      {menuOpen && (
        <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={() => setMenuOpen(false)} />
      )}

      {/* Sidebar (slide-in drawer on mobile, fixed column on desktop) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 max-w-[78vw] bg-[#0b111e] border-r border-slate-800/90 flex flex-col transition-transform duration-200 lg:sticky lg:top-0 lg:h-dvh lg:w-60 lg:shrink-0 lg:translate-x-0 ${
          menuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-4 border-b border-slate-800/80 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 font-bold text-sm">
              IQ
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">IndiQuant AI</div>
              <div className="text-[10px] text-slate-400">NSE / BSE Quant Research</div>
            </div>
          </div>
          <button
            aria-label="Close menu"
            className="lg:hidden p-2 -mr-2 text-slate-400 cursor-pointer"
            onClick={() => setMenuOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-2.5 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => goTo(item.id)}
                className={`w-full flex items-center justify-between px-3 py-3 lg:py-2 rounded-lg text-sm lg:text-xs font-medium transition-colors cursor-pointer ${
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
        <header className="sticky top-0 z-20 h-12 px-3 sm:px-5 border-b border-slate-800/80 bg-[#0b111e]/95 backdrop-blur flex items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2 min-w-0">
            <button
              aria-label="Open menu"
              className="lg:hidden p-2 -ml-2 text-slate-300 cursor-pointer"
              onClick={() => setMenuOpen(true)}
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="font-semibold text-slate-200 truncate">
              {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
            </div>
          </div>
          <div className="flex items-center gap-4 text-slate-400 font-mono-num shrink-0">
            <span className="hidden xl:inline">Market: INDIA (NSE/BSE)</span>
            <span className="hidden md:inline text-sky-300">Feed: Free Delayed/EOD + CSV</span>
            <span className="text-[10px] sm:text-xs">{dashboardData?.clock?.session?.replace(/_/g, ' ') || 'IST'}</span>
          </div>
        </header>

        {!dashboardData && (slowStart || loadError) && (
          <div className="mx-3 sm:mx-5 mt-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {loadError
              ? 'Could not reach the server. It may be waking up (free hosting) — give it a minute, then '
              : 'Waking up the free server — the first load after idle can take up to ~1–2 minutes. '}
            {loadError && (
              <button
                className="underline cursor-pointer"
                onClick={() => {
                  setLoadError(false);
                  loadDashboard().catch(() => setLoadError(true));
                }}
              >
                retry
              </button>
            )}
          </div>
        )}

        <div className="flex-1 p-3 pb-24 sm:p-5 lg:pb-5">
          <ErrorBoundary key={activeTab}>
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
          </ErrorBoundary>
        </div>
      </main>

      {/* Mobile bottom tab bar */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-20 grid grid-cols-6 border-t border-slate-800 bg-[#0b111e]/95 backdrop-blur pb-[env(safe-area-inset-bottom)]">
        {Object.keys(BOTTOM_TABS).map((id) => {
          const item = NAV_ITEMS.find((n) => n.id === id)!;
          const Icon = item.icon;
          const active = activeTab === id;
          return (
            <button
              key={id}
              onClick={() => goTo(id)}
              className={`relative flex flex-col items-center gap-0.5 py-2 text-[10px] cursor-pointer ${
                active ? 'text-emerald-300' : 'text-slate-400'
              }`}
            >
              <Icon className="w-5 h-5" />
              <span className="truncate max-w-full px-0.5">{BOTTOM_TABS[id]}</span>
              {id === 'alerts' && unreadCount > 0 && (
                <span className="absolute top-1 right-[22%] px-1 rounded-full bg-rose-500 text-white text-[9px] font-bold">
                  {unreadCount}
                </span>
              )}
            </button>
          );
        })}
        <button
          onClick={() => setMenuOpen(true)}
          className="flex flex-col items-center gap-0.5 py-2 text-[10px] text-slate-400 cursor-pointer"
        >
          <MoreHorizontal className="w-5 h-5" />
          <span>More</span>
        </button>
      </nav>
    </div>
  );
}

export default App;
