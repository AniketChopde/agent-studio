import React, { useState } from "react";
import { Plus, Bot, ChevronRight, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import type { Agent } from "../../types/agent";

interface SidebarProps {
  agents: Agent[];
  selectedAgentId?: string;
  onSelectAgent: (id: string) => void;
  onCreateAgent: (name: string, slug: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  agents,
  selectedAgentId,
  onSelectAgent,
  onCreateAgent,
}) => {
  const [showModal, setShowModal] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !slug) return;
    onCreateAgent(name, slug);
    setName("");
    setSlug("");
    setShowModal(false);
  };

  const handleNameChange = (val: string) => {
    setName(val);
    setSlug(val.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
  };

  return (
    <aside
      className={`${
        isCollapsed ? "w-14" : "w-64"
      } border-r border-slate-200 bg-white flex flex-col h-[calc(100vh-3.5rem)] transition-all duration-200 shrink-0`}
    >
      <div className="p-3 border-b border-slate-100 flex items-center justify-between gap-1">
        {!isCollapsed && (
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 truncate">
            Agents
          </span>
        )}
        <div className="flex items-center gap-1 ml-auto">
          {!isCollapsed && (
            <button
              onClick={() => setShowModal(true)}
              className="flex items-center gap-1 text-xs font-medium text-sky-600 hover:text-sky-700 hover:bg-sky-50 px-2 py-1 rounded transition"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New</span>
            </button>
          )}
          <button
            onClick={() => setIsCollapsed(!isCollapsed)}
            title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="p-1.5 rounded text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition"
          >
            {isCollapsed ? (
              <PanelLeftOpen className="w-4 h-4" />
            ) : (
              <PanelLeftClose className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {agents.length === 0 ? (
          !isCollapsed && (
            <div className="text-center py-8 text-xs text-slate-400">
              No agents created yet.
            </div>
          )
        ) : (
          agents.map((ag) => {
            const isSelected = ag.id === selectedAgentId;
            return (
              <button
                key={ag.id}
                onClick={() => onSelectAgent(ag.id)}
                title={ag.name}
                className={`w-full flex items-center ${
                  isCollapsed ? "justify-center p-2" : "justify-between p-2.5"
                } rounded-lg text-left text-sm transition ${
                  isSelected
                    ? "bg-sky-50 text-sky-900 font-medium"
                    : "text-slate-700 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center gap-2.5 truncate">
                  <div
                    className={`w-7 h-7 rounded-md flex items-center justify-center shrink-0 ${
                      isSelected
                        ? "bg-sky-600 text-white"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    <Bot className="w-4 h-4" />
                  </div>
                  {!isCollapsed && (
                    <div className="truncate">
                      <div className="truncate text-xs font-medium">{ag.name}</div>
                      <div className="text-[10px] text-slate-400">
                        v{ag.published_version_id ? "pub" : "draft"}
                      </div>
                    </div>
                  )}
                </div>
                {!isCollapsed && isSelected && (
                  <ChevronRight className="w-3.5 h-3.5 text-sky-600 shrink-0" />
                )}
              </button>
            );
          })
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-sm p-5">
            <h3 className="text-base font-semibold text-slate-900 mb-1">Create New Agent</h3>
            <p className="text-xs text-slate-500 mb-4">Define a name and unique slug for your agent.</p>
            <form onSubmit={handleSubmit} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Agent Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Support Assistant"
                  value={name}
                  onChange={(e) => handleNameChange(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Slug (Identifier)</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. support-assistant"
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                />
              </div>
              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100 rounded-lg transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-3 py-1.5 text-xs bg-sky-600 text-white font-medium rounded-lg hover:bg-sky-700 transition"
                >
                  Create Agent
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </aside>
  );
};
