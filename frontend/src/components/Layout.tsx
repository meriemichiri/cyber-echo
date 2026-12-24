import React from "react";
import {
  Activity,
  AlertOctagon,
  Bell,
  Brain,
  ChevronRight,
  Database,
  Home,
  LayoutDashboard,
  Moon,
  Network,
  RefreshCw,
  Shield,
  Sparkles,
  Sun,
} from "lucide-react";
import type { DatasetSource, HealthResponse, PageKey } from "../types/api";

interface LayoutProps {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  datasetSource: DatasetSource;
  onDatasetSourceChange: (src: DatasetSource) => void;
  theme: "dark" | "light";
  onToggleTheme: () => void;
  health: HealthResponse | null;
  demoRunning: boolean;
  onRunQuickDemo: () => void;
  children: React.ReactNode;
}

const NAV_GROUPS: {
  group: string;
  items: { key: PageKey; label: string; icon: React.ComponentType<{ className?: string }> }[];
}[] = [
  {
    group: "OVERVIEW",
    items: [{ key: "overview", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    group: "BEHAVIORAL INTELLIGENCE",
    items: [
      { key: "behavioral-memory", label: "Behavioral Memory", icon: Brain },
      { key: "anomaly-detection", label: "Anomaly Detection", icon: Activity },
      { key: "cyber-echo-graph", label: "Cyber Echo Graph", icon: Network },
    ],
  },
  {
    group: "OPERATIONS",
    items: [{ key: "alerts-investigation", label: "Alerts & Triage", icon: AlertOctagon }],
  },
  {
    group: "SYSTEM",
    items: [{ key: "data-management", label: "Data Management", icon: Database }],
  },
];

const PAGE_TITLES: Record<PageKey, string> = {
  overview: "Real-Time Behavioral Intelligence Overview",
  "behavioral-memory": "Behavioral Memory Profiles",
  "anomaly-detection": "Anomaly Detection & Scoring",
  "cyber-echo-graph": "Entity-Event Relationship Graph",
  "alerts-investigation": "Alerts & Analyst Investigation",
  "data-management": "Data Ingestion & Pipeline Control",
};

const DATASET_OPTIONS: { value: DatasetSource; label: string }[] = [
  { value: "all", label: "All" },
  { value: "synthetic", label: "Synthetic" },
  { value: "lanl", label: "Real LANL" },
  { value: "custom", label: "Custom" },
];

export function Layout({
  activePage,
  onNavigate,
  datasetSource,
  onDatasetSourceChange,
  theme,
  onToggleTheme,
  health,
  demoRunning,
  onRunQuickDemo,
  children,
}: LayoutProps) {
  return (
    <div className="ce-shell min-h-screen flex bg-[#040b0c] text-emerald-50">
      {/* Left Navigation Sidebar */}
      <aside className="ce-sidebar w-64 shrink-0 border-r border-[#14f1c8]/10 bg-[#050e10]/95 flex flex-col justify-between p-4">
        <div>
          {/* Brand */}
          <div className="flex items-center gap-3 px-2 py-2.5 mb-5">
            <div className="w-8 h-8 rounded-lg bg-emerald-50/95 text-[#040b0c] flex items-center justify-center shadow-[0_0_16px_rgba(20,241,200,0.3)]">
              <Shield className="w-4 h-4 stroke-[2.5]" />
            </div>
            <div className="flex items-baseline gap-1">
              <span className="text-base font-bold tracking-tight text-white">Cyber</span>
              <span className="text-sm font-medium text-[#14f1c8]">Echo</span>
            </div>
          </div>

          {/* Grouped Nav */}
          <nav className="space-y-5">
            {NAV_GROUPS.map((section) => (
              <div key={section.group}>
                <div className="px-2.5 mb-1.5 text-[10px] font-semibold tracking-widest uppercase text-teal-200/40">
                  {section.group}
                </div>
                <div className="space-y-1">
                  {section.items.map(({ key, label, icon: Icon }) => {
                    const active = activePage === key;
                    return (
                      <button
                        key={key}
                        onClick={() => onNavigate(key)}
                        className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-[13px] font-medium transition cursor-pointer ${
                          active
                            ? "bg-gradient-to-r from-[#14f1c8]/15 via-[#14f1c8]/5 to-transparent text-white border border-[#14f1c8]/30 shadow-[inset_0_0_12px_rgba(20,241,200,0.08)]"
                            : "text-slate-400 hover:text-emerald-100 hover:bg-white/[0.03] border border-transparent"
                        }`}
                      >
                        <Icon
                          className={`w-4 h-4 shrink-0 ${
                            active ? "text-[#14f1c8]" : "text-slate-500"
                          }`}
                        />
                        <span>{label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </div>

        {/* Bottom Engine Status / Quick Action Card */}
        <div className="ce-card rounded-2xl p-4 text-center space-y-3 mt-6">
          <div className="mx-auto w-9 h-9 rounded-full bg-[#14f1c8]/10 border border-[#14f1c8]/35 flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-[#14f1c8]" />
          </div>
          <div>
            <div className="text-xs font-semibold text-white">AI Behavioral Engine</div>
            <div className="text-[11px] text-slate-400 mt-1 flex items-center justify-center gap-2">
              <span
                className={`inline-block w-1.5 h-1.5 rounded-full ${
                  health?.status === "ok"
                    ? "bg-[#14f1c8] shadow-[0_0_8px_#14f1c8]"
                    : "bg-rose-400"
                }`}
              />
              <span>{health?.status === "ok" ? "FastAPI Online" : "API Offline"}</span>
              <span className="text-slate-600">•</span>
              <span>{health?.model_present ? "ML Ready" : "No Model"}</span>
            </div>
          </div>
          <button
            onClick={onRunQuickDemo}
            disabled={demoRunning}
            className="w-full py-2 px-3 rounded-xl text-xs font-semibold text-[#14f1c8] border border-[#14f1c8]/35 bg-[#14f1c8]/5 hover:bg-[#14f1c8]/15 disabled:opacity-50 transition cursor-pointer"
          >
            {demoRunning ? "Running Pipeline..." : "Load Demo & Run"}
          </button>
        </div>
      </aside>

      {/* Main Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="ce-header h-16 border-b border-[#14f1c8]/10 bg-[#050e10]/70 backdrop-blur-md px-6 flex items-center justify-between gap-4">
          {/* Breadcrumb */}
          <div className="flex items-center gap-2 text-xs text-slate-400 min-w-0">
            <Home className="w-3.5 h-3.5 text-teal-300/70 shrink-0" />
            <ChevronRight className="w-3 h-3 text-slate-600 shrink-0" />
            <span className="text-slate-400">Dashboard</span>
            <ChevronRight className="w-3 h-3 text-slate-600 shrink-0" />
            <span className="text-emerald-50 font-medium truncate">{PAGE_TITLES[activePage]}</span>
          </div>

          {/* Right Controls */}
          <div className="flex items-center gap-3 shrink-0">
            <div className="inline-flex rounded-xl bg-[#071315] border border-[#14f1c8]/15 p-0.5">
              {DATASET_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => onDatasetSourceChange(opt.value)}
                  className={`px-2.5 py-1 text-[11px] font-medium rounded-lg transition cursor-pointer ${
                    datasetSource === opt.value
                      ? "bg-[#14f1c8]/15 text-[#14f1c8] border border-[#14f1c8]/35"
                      : "text-slate-400 hover:text-emerald-100 border border-transparent"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <button
              onClick={onToggleTheme}
              title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
              aria-label={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
              className="w-9 h-9 rounded-xl bg-[#081618] border border-[#14f1c8]/15 hover:border-[#14f1c8]/40 flex items-center justify-center text-slate-300 transition cursor-pointer"
            >
              {theme === "dark" ? (
                <Sun className="w-4 h-4 text-amber-300" />
              ) : (
                <Moon className="w-4 h-4 text-teal-700" />
              )}
            </button>

            <button
              onClick={() => onNavigate("alerts-investigation")}
              title="View Security Alerts"
              className="w-9 h-9 rounded-xl bg-[#081618] border border-[#14f1c8]/15 hover:border-[#14f1c8]/40 flex items-center justify-center text-slate-300 transition cursor-pointer"
            >
              <Bell className="w-4 h-4" />
            </button>

            <button
              onClick={onRunQuickDemo}
              disabled={demoRunning}
              className="flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#0c2426] hover:bg-[#113134] text-emerald-50 border border-[#14f1c8]/30 shadow-[0_0_20px_-6px_rgba(20,241,200,0.4)] disabled:opacity-50 transition cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#14f1c8] ${demoRunning ? "animate-spin" : ""}`} />
              <span>{demoRunning ? "Running..." : "Refresh Data"}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
