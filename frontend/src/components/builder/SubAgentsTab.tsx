import React from "react";
import { Users, Bot } from "lucide-react";
import type { Agent, AgentConfig } from "../../types/agent";

interface SubAgentsTabProps {
  agent: Agent;
  config: AgentConfig;
  allAgents: Agent[];
  onChange: (updated: AgentConfig) => void;
}

export const SubAgentsTab: React.FC<SubAgentsTabProps> = ({ agent, config, allAgents, onChange }) => {
  const publishedAgents = allAgents.filter((a) => a.id !== agent.id && a.published_version_id);
  const attachedIds = new Set((config.sub_agents || []).map((s) => s.sub_agent_id));

  const toggleSubAgent = (subId: string) => {
    const current = config.sub_agents || [];
    const next = attachedIds.has(subId)
      ? current.filter((s) => s.sub_agent_id !== subId)
      : [...current, { sub_agent_id: subId, version_no: null }];
    onChange({ ...config, sub_agents: next });
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Sub-Agents Delegation</h2>
        <p className="text-xs text-slate-500">
          Enable this agent to delegate specialized tasks to other published agents as tools.
        </p>
      </div>

      <div className="space-y-3">
        {publishedAgents.length === 0 ? (
          <div className="p-8 border-2 border-dashed border-slate-200 rounded-xl text-center space-y-2 bg-slate-50">
            <Users className="w-8 h-8 text-sky-600 mx-auto" />
            <h3 className="text-xs font-semibold text-slate-700">No Published Agents Available</h3>
            <p className="text-[11px] text-slate-400 max-w-sm mx-auto">
              Only published agents can be referenced as sub-agents. Publish other agents in your workspace to enable multi-agent delegation.
            </p>
          </div>
        ) : (
          publishedAgents.map((pa) => (
            <div key={pa.id} className="p-3.5 bg-white border border-slate-200 rounded-xl flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center">
                  <Bot className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-semibold text-slate-800">{pa.name}</div>
                  <div className="text-[10px] text-slate-400">slug: {pa.slug}</div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full font-medium">
                  Published
                </span>
                <button
                  onClick={() => toggleSubAgent(pa.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                    attachedIds.has(pa.id)
                      ? "bg-sky-600 text-white border-sky-600 hover:bg-sky-700"
                      : "bg-white text-slate-700 border-slate-200 hover:border-sky-300 hover:bg-sky-50"
                  }`}
                >
                  {attachedIds.has(pa.id) ? "✓ Attached" : "+ Attach"}
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
