import {
  Boxes,
  Check,
  CircleDot,
  Pencil,
  GitBranch,
  Plus,
  Settings,
  Sparkles,
  Search,
  Trash2,
} from "lucide-react";

import { useBranchFlowStore } from "../store/useBranchFlowStore";

export function Sidebar() {
  const workspaces = useBranchFlowStore((state) => state.workspaces);
  const branches = useBranchFlowStore((state) => state.branches);
  const currentWorkspace = useBranchFlowStore((state) => state.currentWorkspace);
  const currentBranch = useBranchFlowStore((state) => state.currentBranch);
  const isLoadingBranches = useBranchFlowStore((state) => state.isLoadingBranches);
  const searchQuery = useBranchFlowStore((state) => state.searchQuery);
  const searchResults = useBranchFlowStore((state) => state.searchResults);
  const createWorkspace = useBranchFlowStore((state) => state.createWorkspace);
  // demo removed
  const createBranch = useBranchFlowStore((state) => state.createBranch);
  const renameBranch = useBranchFlowStore((state) => state.renameBranch);
  const deleteBranch = useBranchFlowStore((state) => state.deleteBranch);
  const selectWorkspace = useBranchFlowStore((state) => state.selectWorkspace);
  const selectBranch = useBranchFlowStore((state) => state.selectBranch);
  const searchWorkspace = useBranchFlowStore((state) => state.searchWorkspace);
  const openSearchResult = useBranchFlowStore((state) => state.openSearchResult);
  const setPage = useBranchFlowStore((state) => state.setPage);

  return (
    <aside className="flex h-screen w-[292px] shrink-0 flex-col border-r border-slate-200 bg-slate-950 text-slate-100">
      <div className="flex h-14 items-center gap-2 border-b border-slate-800 px-4">
        <div className="flex h-8 w-8 items-center justify-center rounded bg-emerald-500 text-slate-950">
          <GitBranch size={18} aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold">BranchFlow</div>
          <div className="truncate text-xs text-slate-400">本地对话分支工作台</div>
        </div>
      </div>

      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <section className="border-b border-slate-800 p-3">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-400">
              <Boxes size={14} aria-hidden="true" />
              工作区
            </div>
            <button
              type="button"
              title="创建工作区"
              onClick={() => void createWorkspace()}
              className="flex h-7 w-7 items-center justify-center rounded border border-slate-700 text-slate-300 hover:border-emerald-400 hover:text-emerald-300"
            >
              <Plus size={15} aria-hidden="true" />
            </button>
          </div>

          <div className="max-h-56 space-y-1 overflow-y-auto pr-1">
            {workspaces.map((workspace) => {
              const active = workspace.id === currentWorkspace?.id;
              return (
                <button
                  key={workspace.id}
                  type="button"
                  onClick={() => void selectWorkspace(workspace)}
                  className={`flex w-full items-center justify-between rounded px-2 py-2 text-left text-sm ${active
                      ? "bg-slate-800 text-white"
                      : "text-slate-300 hover:bg-slate-900 hover:text-white"
                    }`}
                >
                  <span className="min-w-0 truncate">{workspace.name}</span>
                  {active ? <Check size={14} className="shrink-0 text-emerald-300" /> : null}
                </button>
              );
            })}
          </div>
        </section>

        <section className="flex min-h-0 flex-1 flex-col p-3">
          <div className="mb-3">
            <div className="relative">
              <Search
                size={14}
                className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-slate-500"
                aria-hidden="true"
              />
              <input
                value={searchQuery}
                onChange={(event) => void searchWorkspace(event.target.value)}
                placeholder="搜索消息、分支、摘要"
                className="h-9 w-full rounded border border-slate-800 bg-slate-900 pl-8 pr-2 text-sm text-slate-100 placeholder:text-slate-500"
              />
            </div>
            {searchResults.length > 0 ? (
              <div className="mt-2 max-h-48 space-y-1 overflow-y-auto rounded border border-slate-800 bg-slate-950 p-1">
                {searchResults.map((result) => (
                  <button
                    key={`${result.type}-${result.id}`}
                    type="button"
                    onClick={() => void openSearchResult(result)}
                    className="w-full rounded px-2 py-1.5 text-left hover:bg-slate-900"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="min-w-0 truncate text-xs font-medium text-slate-200">
                        {result.title}
                      </span>
                      <span className="shrink-0 rounded border border-slate-700 px-1.5 py-0.5 text-[10px] uppercase text-slate-400">
                        {result.type}
                      </span>
                    </div>
                    <div className="mt-1 line-clamp-2 text-xs text-slate-500">
                      {result.snippet}
                    </div>
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-400">
              <GitBranch size={14} aria-hidden="true" />
              分支
            </div>
            <button
              type="button"
              title="创建分支"
              onClick={() => void createBranch()}
              className="flex h-7 w-7 items-center justify-center rounded border border-slate-700 text-slate-300 hover:border-emerald-400 hover:text-emerald-300"
            >
              <Plus size={15} aria-hidden="true" />
            </button>
          </div>

          <div className="min-h-0 flex-1 space-y-1 overflow-y-auto pr-1">
            {isLoadingBranches ? (
              <div className="px-2 py-3 text-sm text-slate-400">正在加载分支...</div>
            ) : null}
            {!isLoadingBranches && branches.length === 0 ? (
              <div className="px-2 py-3 text-sm text-slate-400">当前工作区还没有分支。</div>
            ) : null}
            {branches.map((branch) => {
              const active = branch.id === currentBranch?.id;
              return (
                <div
                  key={branch.id}
                  className={`w-full rounded px-2 py-2 text-left ${active
                      ? "bg-blue-600 text-white"
                      : "text-slate-300 hover:bg-slate-900 hover:text-white"
                    }`}
                >
                  <div className="flex items-start gap-2">
                    <button
                      type="button"
                      onClick={() => void selectBranch(branch)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="flex items-center gap-2">
                        {branch.is_main ? (
                          <Sparkles
                            size={14}
                            className="shrink-0 text-amber-300"
                            aria-hidden="true"
                          />
                        ) : (
                          <CircleDot
                            size={14}
                            className="shrink-0 text-slate-500"
                            aria-hidden="true"
                          />
                        )}
                        <span className="min-w-0 truncate text-sm font-medium">{branch.title}</span>
                      </div>
                      <div className={`mt-1 text-xs ${active ? "text-blue-100" : "text-slate-500"}`}>
                        {branch.is_main ? "main" : branch.status}
                        {branch.parent_id ? ` · parent #${branch.parent_id}` : ""}
                        {branch.fork_node_id ? ` · fork #${branch.fork_node_id}` : ""}
                      </div>
                    </button>
                    {!branch.is_main ? (
                      <div className="flex shrink-0 gap-1">
                        <button
                          type="button"
                          title="重命名分支"
                          onClick={() => void renameBranch(branch)}
                          className={`flex h-7 w-7 items-center justify-center rounded ${active ? "text-blue-100 hover:bg-blue-500" : "text-slate-500 hover:bg-slate-800"
                            }`}
                        >
                          <Pencil size={13} aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          title="删除分支"
                          onClick={() => void deleteBranch(branch)}
                          className={`flex h-7 w-7 items-center justify-center rounded ${active ? "text-blue-100 hover:bg-blue-500" : "text-slate-500 hover:bg-slate-800"
                            }`}
                        >
                          <Trash2 size={13} aria-hidden="true" />
                        </button>
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <div className="border-t border-slate-800 p-3">
        {/* demo creation removed */}
        <button
          type="button"
          onClick={() => setPage("settings")}
          className="flex h-10 w-full items-center gap-2 rounded border border-slate-800 px-3 text-sm text-slate-300 hover:border-slate-600 hover:bg-slate-900 hover:text-white"
        >
          <Settings size={16} aria-hidden="true" />
          设置
        </button>
      </div>
    </aside>
  );
}
