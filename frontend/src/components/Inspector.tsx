import { GitFork, Info, Merge, Pin, Quote } from "lucide-react";

import { useBranchFlowStore } from "../store/useBranchFlowStore";

export function Inspector() {
  const currentBranch = useBranchFlowStore((state) => state.currentBranch);
  const messages = useBranchFlowStore((state) => state.messages);
  const branchReferences = useBranchFlowStore((state) => state.branchReferences);
  const summaryDraft = useBranchFlowStore((state) => state.summaryDraft);
  const mergeStatus = useBranchFlowStore((state) => state.mergeStatus);
  const generateSummaryDraft = useBranchFlowStore((state) => state.generateSummaryDraft);
  const updateSummaryDraft = useBranchFlowStore((state) => state.updateSummaryDraft);
  const confirmMergeSummary = useBranchFlowStore((state) => state.confirmMergeSummary);
  const starredMessages = messages.filter((message) => message.is_starred);

  return (
    <aside className="flex h-screen w-[332px] shrink-0 flex-col border-l border-slate-200 bg-slate-50">
      <header className="flex h-14 items-center border-b border-slate-200 px-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Info size={17} aria-hidden="true" />
          Inspector
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <section className="rounded border border-slate-200 bg-white p-3 shadow-panel">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">当前分支</div>
          {currentBranch ? (
            <div className="mt-3 space-y-2 text-sm">
              <InfoRow label="名称" value={currentBranch.title} />
              <InfoRow label="状态" value={currentBranch.is_main ? "main" : currentBranch.status} />
              <InfoRow label="分支 ID" value={`#${currentBranch.id}`} />
              <InfoRow label="HEAD" value={formatNullable(currentBranch.head_node_id)} />
              <InfoRow label="消息" value={`${messages.length} 条`} />
            </div>
          ) : (
            <div className="mt-3 text-sm text-slate-500">还没有选择分支。</div>
          )}
        </section>

        <section className="mt-4 rounded border border-slate-200 bg-white p-3 shadow-panel">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
            <GitFork size={14} aria-hidden="true" />
            fork 来源
          </div>
          <div className="mt-3 text-sm text-slate-700">
            {currentBranch?.fork_node_id
              ? `从 message #${currentBranch.fork_node_id} 分叉`
              : "当前分支没有 fork 来源。"}
          </div>
        </section>

        <section className="mt-4 rounded border border-slate-200 bg-white p-3 shadow-panel">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
            <Pin size={14} aria-hidden="true" />
            重要消息
          </div>
          <div className="mt-3 space-y-2">
            {starredMessages.length === 0 ? (
              <div className="text-sm text-slate-500">当前分支还没有标记重要的消息。</div>
            ) : (
              starredMessages.map((message) => (
                <div key={message.id} className="rounded border border-amber-200 bg-amber-50 p-2">
                  <div className="text-xs text-amber-700">message #{message.id}</div>
                  <div className="mt-1 line-clamp-3 text-sm text-amber-950">{message.content}</div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="mt-4 rounded border border-slate-200 bg-white p-3 shadow-panel">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
            <Quote size={14} aria-hidden="true" />
            已引用消息
          </div>
          <div className="mt-3 space-y-2">
            {branchReferences.length === 0 ? (
              <div className="text-sm text-slate-500">当前分支还没有引用回主线的消息。</div>
            ) : (
              branchReferences.map((reference) => (
                <div key={reference.id} className="rounded border border-blue-200 bg-blue-50 p-2">
                  <div className="text-xs text-blue-700">
                    source #{reference.source_message_id} → main #{reference.target_message_id}
                  </div>
                  <div className="mt-1 line-clamp-3 text-sm text-blue-950">
                    {reference.quoted_content}
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="mt-4 rounded border border-slate-200 bg-white p-3 shadow-panel">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
            <Merge size={14} aria-hidden="true" />
            摘要合并
          </div>
          <div className="mt-3 space-y-3">
            <button
              type="button"
              disabled={!currentBranch || currentBranch.is_main}
              onClick={() => void generateSummaryDraft()}
              className="h-9 w-full rounded bg-blue-600 px-3 text-sm font-medium text-white hover:bg-blue-700 disabled:bg-slate-300"
            >
              生成摘要草稿
            </button>
            <textarea
              value={summaryDraft}
              onChange={(event) => updateSummaryDraft(event.target.value)}
              rows={6}
              placeholder="生成或手动填写分支摘要，确认后会以 merge_summary 合并到 main。"
              className="w-full resize-none rounded border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400"
            />
            <button
              type="button"
              disabled={!summaryDraft.trim() || !currentBranch || currentBranch.is_main}
              onClick={() => void confirmMergeSummary()}
              className="h-9 w-full rounded border border-emerald-600 px-3 text-sm font-medium text-emerald-700 hover:bg-emerald-50 disabled:border-slate-300 disabled:text-slate-400"
            >
              确认合并到主线
            </button>
            {mergeStatus ? <div className="text-sm text-slate-600">{mergeStatus}</div> : null}
            {currentBranch?.status === "merged" ? (
              <div className="rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-sm text-emerald-800">
                当前分支已标记为 merged，仍可回看历史。
              </div>
            ) : null}
          </div>
        </section>
      </div>
    </aside>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="shrink-0 text-slate-500">{label}</span>
      <span className="min-w-0 truncate font-medium text-slate-900">{value}</span>
    </div>
  );
}

function formatNullable(value: number | null) {
  return value === null ? "未设置" : `#${value}`;
}
