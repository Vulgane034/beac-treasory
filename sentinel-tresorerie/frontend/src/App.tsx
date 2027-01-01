import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppLayout, BankWorkspace } from "./components/AppLayout";
import { SessionProvider } from "./features/session";
import { AuctionsPage } from "./pages/AuctionsPage";
import { BanksPage } from "./pages/BanksPage";
import { BriefsPage } from "./pages/BriefsPage";
import { CounterpartiesPage } from "./pages/CounterpartiesPage";
import { DataPage } from "./pages/DataPage";
import { FlowsPage } from "./pages/FlowsPage";
import { GroupPage } from "./pages/GroupPage";
import { LoginPage } from "./pages/LoginPage";
import { MaturitiesPage } from "./pages/MaturitiesPage";
import { NormsPage } from "./pages/NormsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PlacementsPage } from "./pages/PlacementsPage";
import { ReceivablesPage } from "./pages/ReceivablesPage";
import { ResiliencePage } from "./pages/ResiliencePage";
import { SecondaryMarketPage } from "./pages/SecondaryMarketPage";
import { YieldCurvePage } from "./pages/YieldCurvePage";
import { ApiError } from "./services/api";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        refetchOnWindowFocus: false,
        // Un refus du serveur (4xx) ne changera pas : inutile de réessayer.
        retry: (count, error) =>
          count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });
}

export default function App({ client }: { client: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      <SessionProvider>
        <Routes>
          <Route path="/connexion" element={<LoginPage />} />
          <Route element={<AppLayout />}>
            <Route index element={<GroupPage />} />
            <Route path="filiales" element={<BanksPage />} />
            <Route element={<BankWorkspace />}>
              <Route path="projection" element={<OverviewPage />} />
              <Route path="placements" element={<PlacementsPage />} />
            </Route>
            <Route path="flux" element={<FlowsPage />} />
            <Route path="echeances" element={<MaturitiesPage />} />
            <Route path="courbe" element={<YieldCurvePage />} />
            <Route path="adjudications" element={<AuctionsPage />} />
            <Route path="secondaire" element={<SecondaryMarketPage />} />
            <Route path="contreparties" element={<CounterpartiesPage />} />
            <Route path="creances" element={<ReceivablesPage />} />
            <Route path="normes" element={<NormsPage />} />
            <Route path="resistance" element={<ResiliencePage />} />
            <Route path="donnees" element={<DataPage />} />
            <Route path="fiches" element={<BriefsPage />} />
            <Route path="fiches/:id" element={<BriefsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </SessionProvider>
    </QueryClientProvider>
  );
}
