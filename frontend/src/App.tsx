import { useEffect, useState } from 'react';
import { api } from './api/client';
import { Layout } from './components/Layout';
import { WhyModal } from './components/WhyModal';
import { DashboardPage } from './pages/DashboardPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { BuildingElementsPage } from './pages/BuildingElementsPage';
import { QuantityCalculatorPage } from './pages/QuantityCalculatorPage';
import { MaterialCalculatorPage } from './pages/MaterialCalculatorPage';
import { BoqGeneratorPage } from './pages/BoqGeneratorPage';
import { RateAnalysisPage } from './pages/RateAnalysisPage';
import { CostEstimationPage } from './pages/CostEstimationPage';
import { AuditValidationPage } from './pages/AuditValidationPage';
import { ScenarioLabPage } from './pages/ScenarioLabPage';
import { MaterialOptimizationPage } from './pages/MaterialOptimizationPage';
import { ProcurementPlannerPage } from './pages/ProcurementPlannerPage';
import { CarbonIntelligencePage } from './pages/CarbonIntelligencePage';
import { DrawingIntelligencePage } from './pages/DrawingIntelligencePage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import type { NavPageId, Project } from './types';

export function App() {
  const [activePage, setActivePage] = useState<NavPageId>('dashboard');
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<number | null>(null);
  const [activeTraceId, setActiveTraceId] = useState<number | null>(null);
  const [recalculating, setRecalculating] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('buildiq_theme') === 'dark');

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('buildiq_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('buildiq_theme', 'light');
    }
  }, [darkMode]);

  const loadProjects = async () => {
    const rows = await api.get<Project[]>('/api/projects');
    setProjects(rows);
    if (rows.length > 0 && (!activeProjectId || !rows.some((p) => p.id === activeProjectId))) {
      setActiveProjectId(rows[0].id);
    } else if (rows.length === 0) {
      setActiveProjectId(null);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const triggerRefresh = () => {
    setRefreshTick((t) => t + 1);
    loadProjects();
  };

  const handleRecalculateAll = async () => {
    if (!activeProjectId) return;
    setRecalculating(true);
    try {
      await api.post(`/api/projects/${activeProjectId}/recalculate`);
      triggerRefresh();
    } finally {
      setRecalculating(false);
    }
  };

  const renderPage = () => {
    switch (activePage) {
      case 'dashboard':
        return (
          <DashboardPage
            onSelectProject={setActiveProjectId}
            onNavigate={setActivePage}
            onOpenTrace={setActiveTraceId}
            refreshTick={refreshTick}
          />
        );
      case 'projects':
        return (
          <ProjectsPage
            projects={projects}
            activeProjectId={activeProjectId}
            onSelectProject={setActiveProjectId}
            onNavigate={setActivePage}
            onRefreshProjects={loadProjects}
          />
        );
      case 'elements':
        return <BuildingElementsPage key={`el-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onOpenTrace={setActiveTraceId} onProjectChanged={triggerRefresh} />;
      case 'quantities':
        return <QuantityCalculatorPage key={`qt-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onOpenTrace={setActiveTraceId} onProjectChanged={triggerRefresh} />;
      case 'materials':
        return <MaterialCalculatorPage key={`mt-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onOpenTrace={setActiveTraceId} onProjectChanged={triggerRefresh} />;
      case 'boq':
        return <BoqGeneratorPage key={`bq-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onOpenTrace={setActiveTraceId} onProjectChanged={triggerRefresh} />;
      case 'rates':
        return <RateAnalysisPage key={`rt-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onProjectChanged={triggerRefresh} />;
      case 'costs':
        return <CostEstimationPage key={`cs-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onOpenTrace={setActiveTraceId} onProjectChanged={triggerRefresh} />;
      case 'validation':
        return <AuditValidationPage key={`vl-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'scenarios':
        return <ScenarioLabPage key={`sc-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'optimization':
        return <MaterialOptimizationPage key={`op-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'procurement':
        return <ProcurementPlannerPage key={`pr-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'carbon':
        return <CarbonIntelligencePage key={`cb-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'drawings':
        return <DrawingIntelligencePage key={`dr-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} onProjectChanged={triggerRefresh} />;
      case 'reports':
        return <ReportsPage key={`rp-${activeProjectId}-${refreshTick}`} projectId={activeProjectId} />;
      case 'settings':
        return <SettingsPage />;
    }
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      projects={projects}
      activeProjectId={activeProjectId}
      onSelectProject={setActiveProjectId}
      onRecalculateAll={handleRecalculateAll}
      recalculating={recalculating}
      darkMode={darkMode}
      onToggleDark={() => setDarkMode((d) => !d)}
    >
      {renderPage()}
      <WhyModal traceId={activeTraceId} onClose={() => setActiveTraceId(null)} />
    </Layout>
  );
}

export default App;
