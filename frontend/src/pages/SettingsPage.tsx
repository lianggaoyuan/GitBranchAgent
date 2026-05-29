import { FormEvent, useEffect, useState, cloneElement, isValidElement } from "react";
import type { ReactNode } from "react";
import { ArrowLeft, KeyRound, PlugZap, Save } from "lucide-react";

import { useBranchFlowStore } from "../store/useBranchFlowStore";
import type { ModelSettings } from "../types";

const initialForm: ModelSettings = {
  provider: "",
  model: "",
  base_url: "",
  api_key: "",
  temperature: null,
  max_tokens: null
};

export function SettingsPage() {
  const modelSettings = useBranchFlowStore((state) => state.modelSettings);
  const workspaceModelSettings = useBranchFlowStore((state) => state.workspaceModelSettings);
  const currentWorkspace = useBranchFlowStore((state) => state.currentWorkspace);
  const error = useBranchFlowStore((state) => state.error);
  const setPage = useBranchFlowStore((state) => state.setPage);
  const loadModelSettings = useBranchFlowStore((state) => state.loadModelSettings);
  const saveModelSettings = useBranchFlowStore((state) => state.saveModelSettings);
  const loadWorkspaceModelSettings = useBranchFlowStore((state) => state.loadWorkspaceModelSettings);
  const saveWorkspaceModelSettings = useBranchFlowStore((state) => state.saveWorkspaceModelSettings);
  const testModelConnection = useBranchFlowStore((state) => state.testModelConnection);
  const modelTestStatus = useBranchFlowStore((state) => state.modelTestStatus);
  const [form, setForm] = useState<ModelSettings>(modelSettings ?? initialForm);
  const [workspaceForm, setWorkspaceForm] = useState<ModelSettings>(initialForm);
  const [isSaving, setIsSaving] = useState(false);
  const [isSavingWorkspace, setIsSavingWorkspace] = useState(false);

  useEffect(() => {
    void loadModelSettings();
    void loadWorkspaceModelSettings();
  }, [currentWorkspace?.id, loadModelSettings, loadWorkspaceModelSettings]);

  useEffect(() => {
    if (modelSettings) {
      setForm({ ...modelSettings, api_key: "" });
    }
  }, [modelSettings]);

  useEffect(() => {
    if (workspaceModelSettings) {
      setWorkspaceForm({ ...workspaceModelSettings, api_key: "" });
    }
  }, [workspaceModelSettings]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSaving(true);
    await saveModelSettings({
      ...form,
      temperature: normalizeNumber(form.temperature),
      max_tokens: normalizeNumber(form.max_tokens)
    });
    setIsSaving(false);
  }

  async function handleWorkspaceSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSavingWorkspace(true);
    await saveWorkspaceModelSettings({
      ...workspaceForm,
      temperature: normalizeNumber(workspaceForm.temperature),
      max_tokens: normalizeNumber(workspaceForm.max_tokens)
    });
    setIsSavingWorkspace(false);
  }

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <header className="flex h-14 items-center border-b border-slate-200 bg-white px-5">
        <button
          type="button"
          onClick={() => setPage("workspace")}
          className="mr-4 flex h-9 w-9 items-center justify-center rounded border border-slate-200 text-slate-600 hover:bg-slate-50"
          title="返回工作台"
        >
          <ArrowLeft size={17} aria-hidden="true" />
        </button>
        <div>
          <h1 className="text-base font-semibold">模型设置</h1>
          <p className="text-xs text-slate-500">配置本地后端调用的模型 provider 和 API Key</p>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-5 py-6">
        <form onSubmit={handleSubmit} className="rounded border border-slate-200 bg-white p-5 shadow-panel">
          <div className="mb-5 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <KeyRound size={17} aria-hidden="true" />
            全局模型配置
          </div>

          {error ? (
            <div className="mb-4 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
              {error}
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Field label="Provider">
              <input
                value={form.provider}
                onChange={(event) => setForm({ ...form, provider: event.target.value })}
                placeholder="anthropic / qwen / openai-compatible"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>

            <Field label="Model">
              <input
                value={form.model}
                onChange={(event) => setForm({ ...form, model: event.target.value })}
                placeholder="claude-3-5-sonnet-latest / qwen-plus"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>

            <Field label="Base URL">
              <input
                value={form.base_url}
                onChange={(event) => setForm({ ...form, base_url: event.target.value })}
                placeholder="OpenAI-compatible endpoint"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>

            <Field label="API Key">
              <input
                value={form.api_key}
                onChange={(event) => setForm({ ...form, api_key: event.target.value })}
                placeholder={modelSettings?.api_key || "保存后只显示脱敏结果"}
                type="password"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>

            <Field label="Temperature">
              <input
                value={form.temperature ?? ""}
                onChange={(event) =>
                  setForm({ ...form, temperature: numberOrNull(event.target.value) })
                }
                inputMode="decimal"
                placeholder="0.2"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>

            <Field label="Max Tokens">
              <input
                value={form.max_tokens ?? ""}
                onChange={(event) =>
                  setForm({ ...form, max_tokens: numberOrNull(event.target.value) })
                }
                inputMode="numeric"
                placeholder="4096"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
          </div>

          <div className="mt-5 rounded border border-blue-200 bg-blue-50 px-3 py-2 text-sm leading-6 text-blue-950">
            工作区默认继承全局模型配置，也可以在下方为当前工作区保存覆盖配置。
            模型调用会产生服务商费用，请确认 provider、model 和额度后再使用。
          </div>

          <div className="mt-5 flex items-center justify-between border-t border-slate-200 pt-4">
            <div className="text-sm text-slate-500">
              当前密钥：{modelSettings?.api_key || "未设置"}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void testModelConnection()}
                className="flex h-10 items-center gap-2 rounded border border-slate-300 px-4 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <PlugZap size={16} aria-hidden="true" />
                测试连接
              </button>
              <button
                type="submit"
                disabled={isSaving}
                className="flex h-10 items-center gap-2 rounded bg-blue-600 px-4 text-sm font-medium text-white hover:bg-blue-700 disabled:bg-slate-300"
              >
                <Save size={16} aria-hidden="true" />
                {isSaving ? "保存中..." : "保存"}
              </button>
            </div>
          </div>
          {modelTestStatus ? (
            <div className="mt-3 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
              {modelTestStatus}
            </div>
          ) : null}
        </form>

        <form
          onSubmit={handleWorkspaceSubmit}
          className="mt-5 rounded border border-slate-200 bg-white p-5 shadow-panel"
        >
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <KeyRound size={17} aria-hidden="true" />
            工作区模型覆盖
          </div>
          <div className="mb-5 text-sm text-slate-500">
            当前工作区：{currentWorkspace?.name ?? "未选择"}。
            未保存覆盖配置时，工作区继承全局模型配置。
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Field label="Provider">
              <input
                value={workspaceForm.provider}
                onChange={(event) =>
                  setWorkspaceForm({ ...workspaceForm, provider: event.target.value })
                }
                placeholder="留空表示继续继承全局配置"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
            <Field label="Model">
              <input
                value={workspaceForm.model}
                onChange={(event) =>
                  setWorkspaceForm({ ...workspaceForm, model: event.target.value })
                }
                placeholder="workspace 专属模型"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
            <Field label="Base URL">
              <input
                value={workspaceForm.base_url}
                onChange={(event) =>
                  setWorkspaceForm({ ...workspaceForm, base_url: event.target.value })
                }
                placeholder="OpenAI-compatible endpoint"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
            <Field label="API Key">
              <input
                value={workspaceForm.api_key}
                onChange={(event) =>
                  setWorkspaceForm({ ...workspaceForm, api_key: event.target.value })
                }
                placeholder={workspaceModelSettings?.api_key || "不填则保留已有覆盖 Key"}
                type="password"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
            <Field label="Temperature">
              <input
                value={workspaceForm.temperature ?? ""}
                onChange={(event) =>
                  setWorkspaceForm({
                    ...workspaceForm,
                    temperature: numberOrNull(event.target.value)
                  })
                }
                inputMode="decimal"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
            <Field label="Max Tokens">
              <input
                value={workspaceForm.max_tokens ?? ""}
                onChange={(event) =>
                  setWorkspaceForm({ ...workspaceForm, max_tokens: numberOrNull(event.target.value) })
                }
                inputMode="numeric"
                className="h-10 w-full rounded border border-slate-300 px-3 text-sm"
              />
            </Field>
          </div>
          <div className="mt-5 flex items-center justify-between border-t border-slate-200 pt-4">
            <div className="text-sm text-slate-500">
              当前作用域：{workspaceModelSettings?.scope === "workspace" ? "工作区覆盖" : "继承全局"}
            </div>
            <button
              type="submit"
              disabled={!currentWorkspace || isSavingWorkspace}
              className="flex h-10 items-center gap-2 rounded bg-slate-900 px-4 text-sm font-medium text-white hover:bg-slate-800 disabled:bg-slate-300"
            >
              <Save size={16} aria-hidden="true" />
              {isSavingWorkspace ? "保存中..." : "保存工作区覆盖"}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  // If child is a valid React element (e.g. an <input>), clone it and
  // ensure it has an `id` and an accessible label (`aria-label`).
  if (isValidElement(children)) {
    const childProps: any = children.props || {};
    const ariaLabel = childProps["aria-label"] || childProps.placeholder || label;
    const generatedId = childProps.id || `field-${label.replace(/\s+/g, "-").toLowerCase()}`;
    const cloned = cloneElement(children as any, {
      id: generatedId,
      "aria-label": ariaLabel,
      ...childProps
    });

    return (
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
        {cloned}
      </label>
    );
  }

  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      {children}
    </label>
  );
}

function numberOrNull(value: string) {
  if (!value.trim()) {
    return null;
  }
  const next = Number(value);
  return Number.isFinite(next) ? next : null;
}

function normalizeNumber(value: number | null) {
  return value === null || Number.isNaN(value) ? null : value;
}
