import React from "react";
import type { AgentConfig } from "../../types/agent";

interface OverviewTabProps {
  config: AgentConfig;
  onChange: (updated: AgentConfig) => void;
  onSave: () => void;
  isSaving: boolean;
  isDirty: boolean;
}

export const OverviewTab: React.FC<OverviewTabProps> = ({
  config,
  onChange,
  onSave,
  isSaving,
  isDirty,
}) => {
  return (
    <div className="space-y-6 max-w-2xl">
      <div className="flex items-center justify-between pb-4 border-b border-slate-200">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Agent Configuration</h2>
          <p className="text-xs text-slate-500">Configure instructions, Google Gemini model tier, and behavior.</p>
        </div>
        <button
          onClick={onSave}
          disabled={!isDirty || isSaving}
          className={`px-4 py-2 text-xs font-medium rounded-lg transition ${
            isDirty
              ? "bg-sky-600 text-white hover:bg-sky-700 shadow-sm"
              : "bg-slate-100 text-slate-400 cursor-not-allowed"
          }`}
        >
          {isSaving ? "Saving..." : isDirty ? "Save Draft Changes" : "Saved"}
        </button>
      </div>

      <div className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Agent Name</label>
          <input
            type="text"
            value={config.name}
            onChange={(e) => onChange({ ...config, name: e.target.value })}
            className="w-full text-xs border border-slate-200 rounded-lg p-2.5 focus:ring-2 focus:ring-sky-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            System Instructions (Prompt)
          </label>
          <p className="text-[11px] text-slate-400 mb-1.5">
            Describe the role, persona, constraints, and instructions for the agent.
          </p>
          <textarea
            rows={6}
            value={config.instructions}
            onChange={(e) => onChange({ ...config, instructions: e.target.value })}
            className="w-full text-xs font-mono border border-slate-200 rounded-lg p-2.5 focus:ring-2 focus:ring-sky-500 outline-none leading-relaxed"
            placeholder="e.g. You are an expert order assistant. Be helpful, concise, and professional..."
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Provider & Tier</label>
            <select
              value={`${config.model.provider}:${config.model.tier}`}
              onChange={(e) => {
                const [provider, tier] = e.target.value.split(":");
                onChange({
                  ...config,
                  model: { ...config.model, provider: provider as any, tier: tier as any },
                });
              }}
              className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none bg-white"
            >
              <option value="gemini:fast">Google Gemini - Fast Tier (Flash)</option>
              <option value="gemini:pro">Google Gemini - Pro Tier (High Reasoning)</option>
              <option value="azure_openai:fast">Azure OpenAI (gpt-4o)</option>
            </select>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-medium text-slate-700">Temperature</label>
              <span className="text-xs text-slate-400">{config.model.temperature}</span>
            </div>
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={config.model.temperature}
              onChange={(e) =>
                onChange({
                  ...config,
                  model: { ...config.model, temperature: parseFloat(e.target.value) },
                })
              }
              className="w-full accent-sky-600 mt-2"
            />
          </div>
        </div>

        {/* Knowledge Search (RAG) Settings */}
        <div className="p-4 bg-sky-50/50 border border-sky-100 rounded-xl space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <span className="text-xs font-semibold text-slate-800">Knowledge Search (RAG)</span>
              <p className="text-[11px] text-slate-500">
                Ground agent responses in documents uploaded under the Knowledge tab.
              </p>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={config.knowledge?.enabled ?? true}
                onChange={(e) =>
                  onChange({
                    ...config,
                    knowledge: {
                      ...config.knowledge,
                      enabled: e.target.checked,
                      top_k: config.knowledge?.top_k ?? 5,
                    },
                  })
                }
                className="sr-only peer"
              />
              <div className="w-9 h-5 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-sky-600"></div>
            </label>
          </div>

          {(config.knowledge?.enabled ?? true) && (
            <div className="pt-2 border-t border-sky-100">
              <div className="flex items-center justify-between mb-1">
                <label className="text-[11px] font-medium text-slate-700">Retrieval Depth (Top-K)</label>
                <span className="text-[11px] font-semibold text-sky-700">{config.knowledge?.top_k ?? 5}</span>
              </div>
              <input
                type="range"
                min="1"
                max="10"
                step="1"
                value={config.knowledge?.top_k ?? 5}
                onChange={(e) =>
                  onChange({
                    ...config,
                    knowledge: {
                      ...config.knowledge,
                      enabled: true,
                      top_k: parseInt(e.target.value, 10),
                    },
                  })
                }
                className="w-full accent-sky-600"
              />
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Welcome Message</label>
          <input
            type="text"
            value={config.welcome_message || ""}
            onChange={(e) => onChange({ ...config, welcome_message: e.target.value })}
            className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
            placeholder="e.g. Hi there! How can I help you today?"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Conversation Starters</label>
          <div className="space-y-2">
            {config.starters.map((starter, idx) => (
              <div key={idx} className="flex gap-2">
                <input
                  type="text"
                  value={starter}
                  onChange={(e) => {
                    const newStarters = [...config.starters];
                    newStarters[idx] = e.target.value;
                    onChange({ ...config, starters: newStarters });
                  }}
                  className="flex-1 text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                />
                <button
                  type="button"
                  onClick={() => {
                    const newStarters = config.starters.filter((_, i) => i !== idx);
                    onChange({ ...config, starters: newStarters });
                  }}
                  className="px-2.5 py-1 text-xs text-red-500 hover:bg-red-50 rounded-lg"
                >
                  Remove
                </button>
              </div>
            ))}
            <button
              type="button"
              onClick={() => onChange({ ...config, starters: [...config.starters, ""] })}
              className="text-xs text-sky-600 font-medium hover:underline"
            >
              + Add starter prompt
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
