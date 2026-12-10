import React, { useEffect, useState } from 'react';
import {
  Shield,
  FileSearch,
  Scale,
  BarChart3,
  HelpCircle,
  Cpu,
  FolderArchive,
  BookMarked,
} from 'lucide-react';
import { api } from './api';
import ContractScreener from './components/ContractScreener';
import PortfolioExplorer from './components/PortfolioExplorer';
import PlaybookStudio from './components/PlaybookStudio';
import SmeQueue from './components/SmeQueue';
import EvaluationDashboard from './components/EvaluationDashboard';
import HelpMethodology from './components/HelpMethodology';

const NAV_ITEMS = [
  { path: '/', label: 'Intake Screener', icon: FileSearch },
  { path: '/portfolio', label: 'Portfolio & Batch', icon: FolderArchive },
  { path: '/playbook', label: 'Playbook Studio', icon: BookMarked },
  { path: '/sme-queue', label: 'Approval Queue', icon: Scale },
  { path: '/evaluation', label: 'Evaluation', icon: BarChart3 },
  { path: '/help', label: 'Help & Guide', icon: HelpCircle },
];

export default function App() {
  const [route, setRoute] = useState(() => window.location.pathname || '/');
  const [activeContract, setActiveContract] = useState(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [modelStatus, setModelStatus] = useState(null);
  const [modeNotice, setModeNotice] = useState('');

  const navigate = (path) => {
    if (path !== window.location.pathname) {
      window.history.pushState({}, '', path);
    }
    setRoute(path);
  };

  useEffect(() => {
    const onPop = () => setRoute(window.location.pathname || '/');
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const refreshStatus = async () => {
    try {
      const [queue, mStatus] = await Promise.all([
        api.getSmeQueue('pending'),
        api.getModelStatus(),
      ]);
      setPendingCount(queue.length);
      setModelStatus(mStatus);
    } catch {
      // ignore initial transient errors
    }
  };

  const refreshActiveContract = async () => {
    if (!activeContract?.id) return;
    try {
      const latest = await api.getContract(activeContract.id);
      setActiveContract(latest);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    refreshStatus();
  }, []);

  useEffect(() => {
    if (route === '/' && activeContract?.id) {
      refreshActiveContract();
    }
  }, [route]);

  const handleToggleModel = async () => {
    if (!modelStatus) return;
    const nextMode = modelStatus.active_mode === 'instant' ? 'legalbert' : 'instant';
    setModeNotice('');
    try {
      const updated = await api.switchModelMode(nextMode);
      setModelStatus(updated);
    } catch (err) {
      setModeNotice(err.message);
      setTimeout(() => setModeNotice(''), 5000);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex items-center gap-2.5 text-left cursor-pointer"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white shadow-xs">
              <Shield className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-tight text-slate-900">
                ClauseGuard <span className="text-indigo-600">HITL</span>
              </div>
              <div className="text-[11px] text-slate-500 hidden sm:block">
                Contract Risk Screener & SME Triage
              </div>
            </div>
          </button>

          <nav className="flex items-center gap-1 overflow-x-auto">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = route === item.path;
              return (
                <button
                  key={item.path}
                  type="button"
                  onClick={() => navigate(item.path)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                    isActive
                      ? 'bg-indigo-50 text-indigo-700 border border-indigo-200'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                  {item.path === '/sme-queue' && pendingCount > 0 && (
                    <span className="ml-0.5 rounded-full bg-amber-500 px-1.5 py-0.2 text-[10px] font-bold text-white tabular-nums">
                      {pendingCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {modelStatus && (
            <button
              type="button"
              onClick={handleToggleModel}
              title={modelStatus.active_model_name}
              className="hidden xl:inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
            >
              <Cpu className="h-3.5 w-3.5 text-indigo-600" />
              <span>
                {modelStatus.active_mode === 'legalbert' ? 'Legal-BERT' : 'Instant Mode'}
              </span>
            </button>
          )}
        </div>

        {modeNotice && (
          <div className="border-t border-amber-200 bg-amber-50 px-4 py-1.5 text-center text-xs text-amber-900">
            {modeNotice}
          </div>
        )}
      </header>

      {/* Main Page Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 sm:px-6 lg:px-8 py-6">
        {route === '/' && (
          <ContractScreener
            activeContract={activeContract}
            setActiveContract={setActiveContract}
            onNavigate={navigate}
            onQueueChanged={refreshStatus}
          />
        )}
        {route === '/portfolio' && (
          <PortfolioExplorer
            onOpenContract={async (contractId) => {
              const loaded = await api.getContract(contractId);
              setActiveContract(loaded);
              navigate('/');
            }}
            onQueueChanged={refreshStatus}
          />
        )}
        {route === '/playbook' && <PlaybookStudio />}
        {route === '/sme-queue' && (
          <SmeQueue
            onReviewSubmitted={() => {
              refreshStatus();
              refreshActiveContract();
            }}
          />
        )}
        {route === '/evaluation' && <EvaluationDashboard />}
        {route === '/help' && <HelpMethodology />}
      </main>
    </div>
  );
}
