import { useEffect } from "react";

import { MainWorkspacePage } from "./pages/MainWorkspacePage";
import { SettingsPage } from "./pages/SettingsPage";
import { useBranchFlowStore } from "./store/useBranchFlowStore";

export default function App() {
  const page = useBranchFlowStore((state) => state.page);
  const initialize = useBranchFlowStore((state) => state.initialize);

  useEffect(() => {
    void initialize();
  }, [initialize]);

  return page === "settings" ? <SettingsPage /> : <MainWorkspacePage />;
}
