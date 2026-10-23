import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Navbar } from './components/layout/Navbar';
import { BlueprintDispatcherPage } from './pages/Dispatcher/BlueprintDispatcherPage';
import { ChangeManagementPage } from './pages/Changes/ChangeManagementPage';
import { ScheduleManagementPage } from './pages/Schedules/ScheduleManagementPage';
import { StepStudio } from './pages/Studio/StepStudio';
import { ActionStudio } from './pages/Studio/ActionStudio';
import { BlueprintStudio } from './pages/Studio/BlueprintStudio';
import { TargetStudio } from './pages/Studio/TargetStudio';
import { LaunchConfigStudio } from './pages/Studio/LaunchConfigStudio';
import { ExecutionListPage } from './pages/Executions/ExecutionListPage';
import { ExecutionDetailPage } from './pages/Executions/ExecutionDetailPage';
import { BlueprintListPage } from './pages/Scenarios/BlueprintListPage';
import { ActionListPage } from './pages/Scenarios/ActionListPage';
import { StepListPage } from './pages/Scenarios/StepListPage';
import { TargetListPage } from './pages/Scenarios/TargetListPage';
import { LaunchConfigListPage } from './pages/Scenarios/LaunchConfigListPage';
import { PullRequestListPage } from './pages/GitOps/PullRequestListPage';
import { PullRequestDetailPage } from './pages/GitOps/PullRequestDetailPage';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <div className="app-container">
        <Navbar />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<ExecutionListPage />} />
            <Route path="/changes" element={<ChangeManagementPage />} />
            <Route path="/dispatcher" element={<BlueprintDispatcherPage />} />
            <Route path="/schedules" element={<ScheduleManagementPage />} />
            <Route path="/scenarios/blueprints" element={<BlueprintListPage />} />
            <Route path="/scenarios/actions" element={<ActionListPage />} />
            <Route path="/scenarios/steps" element={<StepListPage />} />
            <Route path="/scenarios/targets" element={<TargetListPage />} />
            <Route path="/scenarios/launch-configs" element={<LaunchConfigListPage />} />
            <Route path="/studio/step" element={<StepStudio />} />
            <Route path="/studio/steps" element={<StepStudio />} />
            <Route path="/studio/action" element={<ActionStudio />} />
            <Route path="/studio/actions" element={<ActionStudio />} />
            <Route path="/studio/blueprint" element={<BlueprintStudio />} />
            <Route path="/studio/blueprints" element={<BlueprintStudio />} />
            <Route path="/studio/target" element={<TargetStudio />} />
            <Route path="/studio/targets" element={<TargetStudio />} />
            <Route path="/studio/launch-config" element={<LaunchConfigStudio />} />
            <Route path="/studio/launch-configs" element={<LaunchConfigStudio />} />
            <Route path="/studio/action-blueprint" element={<Navigate to="/studio/blueprint" replace />} />
            <Route path="/executions" element={<Navigate to="/dashboard" replace />} />
            <Route path="/executions/:id" element={<ExecutionDetailPage />} />
            <Route path="/executions/by-wf/:workflowId" element={<ExecutionDetailPage />} />
            <Route path="/gitops/prs" element={<PullRequestListPage />} />
            <Route path="/gitops/prs/:prId" element={<PullRequestDetailPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
};
