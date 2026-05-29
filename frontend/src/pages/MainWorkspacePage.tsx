import { ChatPanel } from "../components/ChatPanel";
import { Inspector } from "../components/Inspector";
import { Sidebar } from "../components/Sidebar";
import { useBranchFlowStore } from "../store/useBranchFlowStore";

export function MainWorkspacePage() {
  const isBooting = useBranchFlowStore((state) => state.isBooting);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-100 text-slate-900">
      <Sidebar />
      <ChatPanel />
      <Inspector />
      {isBooting ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-white/70 backdrop-blur-sm">
          <div className="rounded border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 shadow-panel">
            正在连接 BranchFlow 后端...
          </div>
        </div>
      ) : null}
    </div>
  );
}
