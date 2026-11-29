import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Header } from "../components/layout/Header";
import { Sidebar } from "../components/layout/Sidebar";
import { OverviewTab } from "../components/builder/OverviewTab";
import { KnowledgeTab } from "../components/builder/KnowledgeTab";
import { ToolsTab } from "../components/builder/ToolsTab";
import { FlowsTab } from "../components/builder/FlowsTab";
import { SubAgentsTab } from "../components/builder/SubAgentsTab";
import { PublishTab } from "../components/builder/PublishTab";
import { TestChatPanel } from "../components/chat/TestChatPanel";
import { api } from "../api/client";
import type { Agent, AgentConfig } from "../types/agent";

export const AgentBuilderPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null);
  const [draftConfig, setDraftConfig] = useState<AgentConfig | null>(null);
  const [activeTab, setActiveTab] = useState<"overview" | "knowledge" | "tools" | "flows" | "subagents" | "publish">("overview");
  const [isDirty, setIsDirty] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  const fetchAgents = async () => {
    try {
      const list = await api.getAgents();
      setAgents(list);
      if (list.length > 0 && !id) {
        navigate(`/agents/${list[0].id}`);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const loadAgent = async (agentId: string) => {
    try {
      const data = await api.getAgent(agentId);
      setSelectedAgent(data);
      setDraftConfig(data.draft_config);
      setIsDirty(false);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchAgents();
  }, []);

  useEffect(() => {
    if (id) {
      loadAgent(id);
    }
  }, [id]);

  const handleCreateAgent = async (name: string, slug: string) => {
    try {
      const created = await api.createAgent({
        name,
        slug,
        instructions: "You are a helpful customer support agent.",
      });
      await fetchAgents();
      navigate(`/agents/${created.id}`);
    } catch (e: any) {
      alert(e.message || "Failed to create agent");
    }
  };

  const handleConfigChange = (updated: AgentConfig) => {
    setDraftConfig(updated);
    setIsDirty(true);
  };

  const handleSave = async () => {
    if (!selectedAgent || !draftConfig) return;
    setIsSaving(true);
    try {
      const updated = await api.updateAgent(selectedAgent.id, {
        name: draftConfig.name,
        draft_config: draftConfig,
      });
      setSelectedAgent(updated);
      setIsDirty(false);
    } catch (e: any) {
      alert(e.message || "Failed to save draft changes");
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Header />
      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          agents={agents}
          selectedAgentId={id}
          onSelectAgent={(agentId) => navigate(`/agents/${agentId}`)}
          onCreateAgent={handleCreateAgent}
        />

        <main className="flex-1 flex flex-col overflow-hidden bg-white">
          {selectedAgent && draftConfig ? (
            <>
              {/* Tab Navigation */}
              <div className="h-11 border-b border-slate-200 px-6 flex items-center gap-6 overflow-x-auto">
                <button
                  onClick={() => setActiveTab("overview")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "overview"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Overview
                </button>
                <button
                  onClick={() => setActiveTab("knowledge")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "knowledge"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Knowledge (RAG)
                </button>
                <button
                  onClick={() => setActiveTab("tools")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "tools"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Tools & Connectors
                </button>
                <button
                  onClick={() => setActiveTab("flows")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "flows"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Deterministic Flows
                </button>
                <button
                  onClick={() => setActiveTab("subagents")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "subagents"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Sub-Agents
                </button>
                <button
                  onClick={() => setActiveTab("publish")}
                  className={`h-full text-xs font-medium border-b-2 transition whitespace-nowrap ${
                    activeTab === "publish"
                      ? "border-sky-600 text-sky-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  Publish & Keys
                </button>
              </div>

              {/* Tab Content */}
              <div className={`flex-1 ${activeTab === "flows" ? "overflow-hidden p-0 flex flex-col" : "overflow-y-auto p-6"}`}>
                {activeTab === "overview" && (
                  <OverviewTab
                    config={draftConfig}
                    onChange={handleConfigChange}
                    onSave={handleSave}
                    isSaving={isSaving}
                    isDirty={isDirty}
                  />
                )}
                {activeTab === "knowledge" && (
                  <KnowledgeTab agentId={selectedAgent.id} />
                )}
                {activeTab === "tools" && (
                  <ToolsTab agentId={selectedAgent.id} />
                )}
                {activeTab === "flows" && (
                  <FlowsTab
                    agentId={selectedAgent.id}
                    agent={selectedAgent}
                    config={draftConfig}
                    onChangeConfig={handleConfigChange}
                    onSave={handleSave}
                    isDirty={isDirty}
                  />
                )}
                {activeTab === "subagents" && (
                  <SubAgentsTab
                    agent={selectedAgent}
                    config={draftConfig}
                    allAgents={agents}
                    onChange={handleConfigChange}
                  />
                )}
                {activeTab === "publish" && (
                  <PublishTab
                    agent={selectedAgent}
                    config={draftConfig}
                    onRefreshAgent={() => loadAgent(selectedAgent.id)}
                  />
                )}
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-400">
              Select or create an agent from the sidebar to begin.
            </div>
          )}
        </main>

        {selectedAgent && draftConfig && (
          <TestChatPanel
            agentId={selectedAgent.id}
            config={draftConfig}
            isDraftDirty={isDirty}
          />
        )}
      </div>
    </div>
  );
};
