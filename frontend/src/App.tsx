import { useEffect, useState } from "react";
import { api } from "./api/client";
import { Layout } from "./components/Layout";
import { AlertsInvestigationPage } from "./pages/AlertsInvestigationPage";
import { AnomalyDetectionPage } from "./pages/AnomalyDetectionPage";
import { BehavioralMemoryPage } from "./pages/BehavioralMemoryPage";
import { CyberEchoGraphPage } from "./pages/CyberEchoGraphPage";
import { DataManagementPage } from "./pages/DataManagementPage";
import { OverviewPage } from "./pages/OverviewPage";
import type { DatasetSource, HealthResponse, PageKey } from "./types/api";

export function App() {
  const [activePage, setActivePage] = useState<PageKey>("overview");
  const [visitedPages, setVisitedPages] = useState<Set<PageKey>>(() => new Set(["overview"]));
  const [datasetSource, setDatasetSource] = useState<DatasetSource>("all");
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    const saved = localStorage.getItem("cyber-echo-theme");
    return saved === "light" ? "light" : "dark";
  });
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);
  const [demoRunning, setDemoRunning] = useState(false);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove("dark", "light");
    root.classList.add(theme);
    localStorage.setItem("cyber-echo-theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));

  const handleNavigate = (page: PageKey) => {
    setActivePage(page);
    setVisitedPages((prev) => {
      if (prev.has(page)) return prev;
      const next = new Set(prev);
      next.add(page);
      return next;
    });
  };

  const refreshHealth = () => {
    api
      .health()
      .then(setHealth)
      .catch(() => setHealth(null));
  };

  useEffect(() => {
    refreshHealth();
  }, [refreshTick]);

  const handleQuickDemo = async () => {
    setDemoRunning(true);
    try {
      await api.runDemo(0.05, true);
      setRefreshTick((t) => t + 1);
    } finally {
      setDemoRunning(false);
    }
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={handleNavigate}
      datasetSource={datasetSource}
      onDatasetSourceChange={setDatasetSource}
      theme={theme}
      onToggleTheme={toggleTheme}
      health={health}
      demoRunning={demoRunning}
      onRunQuickDemo={handleQuickDemo}
    >
      {visitedPages.has("overview") && (
        <div className={activePage === "overview" ? "block" : "hidden"}>
          <OverviewPage
            datasetSource={datasetSource}
            refreshTick={refreshTick}
            onSelectSource={setDatasetSource}
            onRunDemo={handleQuickDemo}
            onNavigate={handleNavigate}
          />
        </div>
      )}
      {visitedPages.has("behavioral-memory") && (
        <div className={activePage === "behavioral-memory" ? "block" : "hidden"}>
          <BehavioralMemoryPage datasetSource={datasetSource} refreshTick={refreshTick} />
        </div>
      )}
      {visitedPages.has("anomaly-detection") && (
        <div className={activePage === "anomaly-detection" ? "block" : "hidden"}>
          <AnomalyDetectionPage datasetSource={datasetSource} refreshTick={refreshTick} />
        </div>
      )}
      {visitedPages.has("cyber-echo-graph") && (
        <div className={activePage === "cyber-echo-graph" ? "block" : "hidden"}>
          <CyberEchoGraphPage datasetSource={datasetSource} refreshTick={refreshTick} />
        </div>
      )}
      {visitedPages.has("alerts-investigation") && (
        <div className={activePage === "alerts-investigation" ? "block" : "hidden"}>
          <AlertsInvestigationPage datasetSource={datasetSource} refreshTick={refreshTick} />
        </div>
      )}
      {visitedPages.has("data-management") && (
        <div className={activePage === "data-management" ? "block" : "hidden"}>
          <DataManagementPage
            refreshTick={refreshTick}
            onPipelineCompleted={() => setRefreshTick((t) => t + 1)}
          />
        </div>
      )}
    </Layout>
  );
}

export default App;
