import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { queryClient } from "./api/queryClient";
import AppShell from "./components/layout/AppShell";
import DashboardPage from "./pages/DashboardPage";
import BondsPage from "./pages/BondsPage";
import ERPPage from "./pages/ERPPage";
import StockPage from "./pages/StockPage";
import MacroPage from "./pages/MacroPage";
import InsurancePage from "./pages/InsurancePage";
import AnalysisPage from "./pages/AnalysisPage";

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/bonds" element={<BondsPage />} />
            <Route path="/erp" element={<ERPPage />} />
            <Route path="/stocks" element={<StockPage />} />
            <Route path="/macro" element={<MacroPage />} />
            <Route path="/insurance" element={<InsurancePage />} />
            <Route path="/analysis" element={<AnalysisPage />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  );
}
