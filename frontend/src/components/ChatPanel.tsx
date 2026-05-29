import { FormEvent, useMemo, useState } from "react";
import { AlertCircle, GitFork, Loader2, Pin, Quote, SendHorizontal, X } from "lucide-react";

import { useBranchFlowStore } from "../store/useBranchFlowStore";
import type { Message } from "../types";

export function ChatPanel() {
  const currentBranch = useBranchFlowStore((state) => state.currentBranch);
  const messages = useBranchFlowStore((state) => state.messages);
  const error = useBranchFlowStore((state) => state.error);
  const isSending = useBranchFlowStore((state) => state.isSending);
  const isLoadingMessages = useBranchFlowStore((state) => state.isLoadingMessages);
  const sendMessage = useBranchFlowStore((state) => state.sendMessage);
  const forkFromMessage = useBranchFlowStore((state) => state.forkFromMessage);
  const toggleStarMessage = useBranchFlowStore((state) => state.toggleStarMessage);
  const referenceMessageToMain = useBranchFlowStore((state) => state.referenceMessageToMain);
  const clearError = useBranchFlowStore((state) => state.clearError);
  const [draft, setDraft] = useState("");
  const [forkTarget, setForkTarget] = useState<Message | null>(null);
  const [forkName, setForkName] = useState("");
  const [forkDescription, setForkDescription] = useState("");
  const [isForking, setIsForking] = useState(false);
  const [referenceTarget, setReferenceTarget] = useState<Message | null>(null);
  const [quotedContent, setQuotedContent] = useState("");
  const [userNote, setUserNote] = useState("");
  const [isReferencing, setIsReferencing] = useState(false);

  const title = currentBranch?.title ?? "未选择分支";
  const canSend = Boolean(currentBranch) && draft.trim().length > 0 && !isSending;
  const visibleMessages = useMemo(
    () => messages.filter((message) => message.node_type !== "error"),
    [messages]
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = draft.trim();
    if (!content) {
      return;
    }
    setDraft("");
    void sendMessage(content);
  }

  return (
    <main className="flex h-screen min-w-0 flex-1 flex-col bg-white">
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 px-5">
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold text-slate-950">{title}</h1>
          <p className="truncate text-xs text-slate-500">
            {currentBranch
              ? `branch #${currentBranch.id}${currentBranch.is_main ? " · main" : ""}`
              : "选择一个工作区和分支后开始对话"}
          </p>
        </div>
        <div className="rounded border border-slate-200 px-2 py-1 text-xs text-slate-600">
          localhost
        </div>
      </header>

      {error ? (
        <div className="mx-5 mt-4 flex items-start gap-3 rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
          <div className="min-w-0 flex-1">{error}</div>
          <button
            type="button"
            onClick={clearError}
            className="shrink-0 text-xs font-medium text-amber-800 hover:text-amber-950"
          >
            关闭
          </button>
        </div>
      ) : null}

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
        {isLoadingMessages ? (
          <div className="flex h-full items-center justify-center text-sm text-slate-500">
            正在读取消息...
          </div>
        ) : null}

        {!isLoadingMessages && !currentBranch ? (
          <EmptyState title="请选择分支" detail="左侧选择工作区和分支后，这里会显示对应的对话历史。" />
        ) : null}

        {!isLoadingMessages && currentBranch && visibleMessages.length === 0 ? (
          <EmptyState title="当前分支暂无消息" detail="发送第一条消息，BranchFlow 会把它记录在当前分支。" />
        ) : null}

        <div className="mx-auto flex max-w-3xl flex-col gap-3">
          {visibleMessages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              onFork={(target) => {
                setForkTarget(target);
                setForkName(`branch-from-${target.id}`);
                setForkDescription("");
              }}
              onToggleStar={(target) => void toggleStarMessage(target)}
              onReference={(target) => {
                setReferenceTarget(target);
                setQuotedContent(target.content);
                setUserNote("");
              }}
            />
          ))}
          {isSending ? (
            <div className="flex items-center gap-2 self-start rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500">
              <Loader2 size={15} className="animate-spin" aria-hidden="true" />
              正在调用模型...
            </div>
          ) : null}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="shrink-0 border-t border-slate-200 bg-slate-50 p-4">
        <div className="mx-auto flex max-w-3xl items-end gap-3">
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={currentBranch ? "输入当前分支的问题或想法..." : "请先选择分支"}
            disabled={!currentBranch || isSending}
            rows={3}
            className="min-h-20 flex-1 resize-none rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-panel placeholder:text-slate-400 disabled:bg-slate-100"
          />
          <button
            type="submit"
            disabled={!canSend}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded bg-blue-600 text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            title="发送"
          >
            {isSending ? (
              <Loader2 size={17} className="animate-spin" aria-hidden="true" />
            ) : (
              <SendHorizontal size={17} aria-hidden="true" />
            )}
          </button>
        </div>
      </form>

      {forkTarget ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 px-4">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const name = forkName.trim();
              if (!name) return;
              setIsForking(true);
              void forkFromMessage(forkTarget.id, name, forkDescription.trim() || null).finally(
                () => {
                  setIsForking(false);
                  setForkTarget(null);
                }
              );
            }}
            className="w-full max-w-md rounded border border-slate-200 bg-white p-4 shadow-lg"
          >
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="text-sm font-semibold text-slate-950">从消息创建分支</div>
                <div className="text-xs text-slate-500">fork message #{forkTarget.id}</div>
              </div>
              <button
                type="button"
                title="关闭"
                onClick={() => setForkTarget(null)}
                className="flex h-8 w-8 items-center justify-center rounded text-slate-500 hover:bg-slate-100"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-slate-700">分支名称</span>
              <input
                value={forkName}
                onChange={(event) => setForkName(event.target.value)}
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
                autoFocus
              />
            </label>

            <label className="mt-3 block">
              <span className="mb-1 block text-sm font-medium text-slate-700">描述</span>
              <textarea
                value={forkDescription}
                onChange={(event) => setForkDescription(event.target.value)}
                rows={3}
                className="w-full resize-none rounded border border-slate-300 px-3 py-2 text-sm"
                placeholder="可选：这个分支要探索什么？"
              />
            </label>

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setForkTarget(null)}
                className="h-9 rounded border border-slate-300 px-3 text-sm text-slate-700 hover:bg-slate-50"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={isForking || !forkName.trim()}
                className="flex h-9 items-center gap-2 rounded bg-blue-600 px-3 text-sm font-medium text-white hover:bg-blue-700 disabled:bg-slate-300"
              >
                <GitFork size={15} aria-hidden="true" />
                {isForking ? "创建中..." : "创建并切换"}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {referenceTarget ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 px-4">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const content = quotedContent.trim();
              if (!content) return;
              setIsReferencing(true);
              void referenceMessageToMain(
                referenceTarget,
                content,
                userNote.trim() || null
              ).finally(() => {
                setIsReferencing(false);
                setReferenceTarget(null);
              });
            }}
            className="w-full max-w-lg rounded border border-slate-200 bg-white p-4 shadow-lg"
          >
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="text-sm font-semibold text-slate-950">引用回主线</div>
                <div className="text-xs text-slate-500">source message #{referenceTarget.id}</div>
              </div>
              <button
                type="button"
                title="关闭"
                onClick={() => setReferenceTarget(null)}
                className="flex h-8 w-8 items-center justify-center rounded text-slate-500 hover:bg-slate-100"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-slate-700">引用内容</span>
              <textarea
                value={quotedContent}
                onChange={(event) => setQuotedContent(event.target.value)}
                rows={5}
                className="w-full resize-none rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </label>

            <label className="mt-3 block">
              <span className="mb-1 block text-sm font-medium text-slate-700">备注</span>
              <input
                value={userNote}
                onChange={(event) => setUserNote(event.target.value)}
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
                placeholder="可选：为什么引用到主线？"
              />
            </label>

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setReferenceTarget(null)}
                className="h-9 rounded border border-slate-300 px-3 text-sm text-slate-700 hover:bg-slate-50"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={isReferencing || !quotedContent.trim()}
                className="flex h-9 items-center gap-2 rounded bg-blue-600 px-3 text-sm font-medium text-white hover:bg-blue-700 disabled:bg-slate-300"
              >
                <Quote size={15} aria-hidden="true" />
                {isReferencing ? "引用中..." : "引用到主线"}
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </main>
  );
}

function MessageBubble({
  message,
  onFork,
  onToggleStar,
  onReference
}: {
  message: Message;
  onFork: (message: Message) => void;
  onToggleStar: (message: Message) => void;
  onReference: (message: Message) => void;
}) {
  const isUser = message.role === "user";
  const isAssistant = message.role === "assistant";
  const isSummary = message.role === "summary";
  const isBranchReference = message.message_type === "branch_reference";
  const isMergeSummary = message.message_type === "merge_summary";
  const metadata = parseMetadata(message.metadata);

  if (isBranchReference) {
    return (
      <article className="group relative max-w-[88%] self-start rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm leading-6 text-amber-950">
        <div className="mb-1 flex items-center justify-between gap-3 text-xs text-amber-800">
          <span>来自分支「{metadata.source_branch_title ?? "未知分支"}」的引用</span>
          <span>#{message.id}</span>
        </div>
        <div className="whitespace-pre-wrap break-words">
          {metadata.quoted_content ?? stripReferencePrefix(message.content)}
        </div>
        <div className="mt-2 text-xs text-amber-800">
          source branch #{metadata.source_branch_id ?? "-"} · message #
          {metadata.source_message_id ?? "-"}
        </div>
      </article>
    );
  }

  if (isMergeSummary) {
    return (
      <article className="group relative max-w-[88%] self-start rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm leading-6 text-emerald-950">
        <div className="mb-1 flex items-center justify-between gap-3 text-xs text-emerald-800">
          <span>来自分支「{metadata.source_branch_title ?? "未知分支"}」的合并摘要</span>
          <span>#{message.id}</span>
        </div>
        <div className="whitespace-pre-wrap break-words">
          {metadata.summary_content ?? stripMergePrefix(message.content)}
        </div>
        <div className="mt-2 text-xs text-emerald-800">
          source branch #{metadata.source_branch_id ?? "-"}
          {message.created_at ? ` · ${message.created_at}` : ""}
        </div>
      </article>
    );
  }

  return (
    <article
      className={`max-w-[82%] rounded border px-3 py-2 text-sm leading-6 ${
        isUser
          ? "self-end border-blue-200 bg-blue-50 text-blue-950"
          : isAssistant
            ? "self-start border-slate-200 bg-white text-slate-900 shadow-panel"
            : isSummary
              ? "self-start border-emerald-200 bg-emerald-50 text-emerald-950"
              : "self-start border-slate-200 bg-slate-50 text-slate-700"
      } group relative`}
    >
      <div className="mb-1 flex items-center justify-between gap-3 text-xs text-slate-500">
        <span>{roleLabel(message.role)}</span>
        <span>#{message.id}</span>
      </div>
      <div className="whitespace-pre-wrap break-words">{message.content}</div>
      <div
        className={`mt-2 hidden items-center gap-1 group-hover:flex ${
          isUser ? "justify-end" : "justify-start"
        }`}
      >
        <button
          type="button"
          onClick={() => onFork(message)}
          className="flex h-7 items-center gap-1 rounded border border-slate-200 bg-white px-2 text-xs text-slate-600 hover:border-blue-300 hover:text-blue-700"
        >
          <GitFork size={13} aria-hidden="true" />
          从这里创建分支
        </button>
        <button
          type="button"
          onClick={() => onToggleStar(message)}
          title={message.is_starred ? "取消标记重要" : "标记重要"}
          className={`flex h-7 w-7 items-center justify-center rounded border border-slate-200 bg-white ${
            message.is_starred ? "text-amber-500" : "text-slate-400"
          }`}
        >
          <Pin size={13} aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={() => onReference(message)}
          title="引用回主线"
          className="flex h-7 w-7 items-center justify-center rounded border border-slate-200 bg-white text-slate-400 hover:text-blue-700"
        >
          <Quote size={13} aria-hidden="true" />
        </button>
      </div>
    </article>
  );
}

function parseMetadata(metadata: string | null): Record<string, string | number | null> {
  if (!metadata) return {};
  try {
    return JSON.parse(metadata) as Record<string, string | number | null>;
  } catch {
    return {};
  }
}

function stripReferencePrefix(content: string) {
  const marker = "的引用：";
  const index = content.indexOf(marker);
  return index >= 0 ? content.slice(index + marker.length) : content;
}

function stripMergePrefix(content: string) {
  const marker = "的合并摘要：";
  const index = content.indexOf(marker);
  return index >= 0 ? content.slice(index + marker.length) : content;
}

function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="flex h-full items-center justify-center">
      <div className="max-w-sm text-center">
        <div className="text-sm font-medium text-slate-800">{title}</div>
        <div className="mt-1 text-sm text-slate-500">{detail}</div>
      </div>
    </div>
  );
}

function roleLabel(role: string) {
  if (role === "user") return "user";
  if (role === "assistant") return "assistant";
  if (role === "summary") return "summary";
  return role;
}
