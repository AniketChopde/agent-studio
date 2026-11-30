import React, { useState, useEffect } from "react";
import { Plus, Trash2, Play, ShieldCheck, Code, Globe } from "lucide-react";
import { getAuthToken, API_BASE } from "../../api/client";

interface ToolsTabProps {
  agentId: string;
}

export const ToolsTab: React.FC<ToolsTabProps> = ({ agentId }) => {
  const [tools, setTools] = useState<any[]>([]);
  const [showModal, setShowModal] = useState(false);
  const [testModalTool, setTestModalTool] = useState<any | null>(null);
  const [testResult, setTestResult] = useState<any | null>(null);
  const [testLoading, setTestLoading] = useState(false);

  // Form State
  const [name, setName] = useState("");
  const [kind, setKind] = useState("http");
  const [description, setDescription] = useState("");
  const [url, setUrl] = useState("https://httpbin.org/get?query={query}");
  const [method, setMethod] = useState("GET");
  const [headerKey, setHeaderKey] = useState("Authorization");
  const [headerVal, setHeaderVal] = useState("Bearer {{secret:API_KEY}}");
  const [secretVal, setSecretVal] = useState("");

  const fetchTools = async () => {
    try {
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/agents/${agentId}/tools`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        setTools(await res.json());
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchTools();
  }, [agentId]);

  const handleCreateTool = async (e: React.FormEvent) => {
    e.preventDefault();
    const token = getAuthToken();

    const config: any = {
      description,
      request: {
        method,
        url,
        headers: headerKey ? { [headerKey]: headerVal } : {},
      },
      params_schema: {
        properties: { query: { type: "string", description: "Search query or input" } },
      },
    };

    const secrets = secretVal ? { API_KEY: secretVal } : undefined;

    try {
      const res = await fetch(`${API_BASE}/agents/${agentId}/tools`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          name: name.toLowerCase().replace(/[^a-z0-9_]+/g, "_"),
          kind,
          description,
          config,
          secrets,
        }),
      });

      if (res.ok) {
        setShowModal(false);
        setName("");
        setDescription("");
        setSecretVal("");
        fetchTools();
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleEnableBuiltin = async (builtinName: string, builtinDesc: string) => {
    const token = getAuthToken();
    try {
      const res = await fetch(`${API_BASE}/agents/${agentId}/tools`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          name: builtinName,
          kind: "builtin",
          description: builtinDesc,
          config: { description: builtinDesc },
        }),
      });
      if (res.ok) {
        fetchTools();
        window.dispatchEvent(new CustomEvent("agent-tools-updated", { detail: { agentId } }));
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleDeleteTool = async (toolId: string) => {
    if (!confirm("Are you sure you want to delete this tool?")) return;
    const token = getAuthToken();
    await fetch(`${API_BASE}/agents/${agentId}/tools/${toolId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    setTools(tools.filter((t) => t.id !== toolId));
  };

  const handleRunTest = async () => {
    if (!testModalTool) return;
    setTestLoading(true);
    setTestResult(null);
    try {
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/tools/${testModalTool.id}/test`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ sample_args: { query: "test-query-123" } }),
      });
      const data = await res.json();
      setTestResult(data);
    } catch (err: any) {
      setTestResult({ success: false, error: err.message });
    } finally {
      setTestLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center justify-between pb-4 border-b border-slate-200">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Tools & Connectors</h2>
          <p className="text-xs text-slate-500">
            Equip your agent with REST API connectors, MCP servers, and secure code execution.
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 bg-sky-600 text-white text-xs font-medium rounded-lg hover:bg-sky-700 transition"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Tool</span>
        </button>
      </div>

      {/* Built-in Capabilities */}
      <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2.5">
        <div className="text-xs font-semibold text-slate-800">Built-in Capabilities (1-Click Add)</div>
        <div className="flex flex-wrap gap-2">
          {[
            { name: "web_fetch_page", desc: "Compliant public web scraper (robots.txt + SSRF guard)" },
            { name: "sales_suite", desc: "Sales CRM tools (research, score, draft, approve, KPIs, CSV)" },
            { name: "appointment_booking", desc: "Check availability, book, list, and cancel appointments" },
            { name: "ticket_resolution", desc: "Create, lookup, and resolve support tickets" },
            { name: "internet_search", desc: "Search live web & latest news (internet_search, search_news)" },
            { name: "voice_support", desc: "Deepgram Voice communication (STT -> LLM -> TTS)" },
            { name: "code_interpreter", desc: "Sandboxed Python execution" },
          ].map((b) => {
            const added = tools.some((t) => t.name === b.name);
            return (
              <button
                key={b.name}
                disabled={added}
                onClick={() => handleEnableBuiltin(b.name, b.desc)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                  added
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200 cursor-default"
                    : "bg-white hover:bg-sky-50 text-slate-700 border-slate-200 hover:border-sky-300"
                }`}
              >
                {added ? `✓ ${b.name}` : `+ ${b.name}`}
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-2">
        {tools.length === 0 ? (
          <div className="text-xs text-slate-400 py-8 text-center border border-slate-100 rounded-lg">
            No tools configured for this agent yet.
          </div>
        ) : (
          tools.map((t) => (
            <div
              key={t.id}
              className="flex items-center justify-between p-3.5 bg-white border border-slate-200 rounded-xl shadow-xs"
            >
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center">
                  {t.kind === "builtin" ? <Code className="w-4 h-4" /> : <Globe className="w-4 h-4" />}
                </div>
                <div>
                  <div className="text-xs font-semibold text-slate-800 flex items-center gap-2">
                    <span>{t.name}</span>
                    <span className="text-[10px] font-normal uppercase px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                      {t.kind}
                    </span>
                    {t.has_secrets && (
                      <span className="flex items-center gap-0.5 text-[10px] text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded">
                        <ShieldCheck className="w-3 h-3" /> Encrypted Secrets
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">{t.config?.description || "No description"}</div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    setTestModalTool(t);
                    setTestResult(null);
                  }}
                  className="flex items-center gap-1 px-2.5 py-1 text-xs text-sky-600 bg-sky-50 hover:bg-sky-100 rounded-lg transition"
                >
                  <Play className="w-3 h-3" />
                  <span>Test</span>
                </button>
                <button
                  onClick={() => handleDeleteTool(t.id)}
                  className="p-1 text-slate-400 hover:text-red-500 rounded transition"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Add Tool Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6 space-y-4">
            <h3 className="text-base font-semibold text-slate-900">Add New Tool</h3>
            <form onSubmit={handleCreateTool} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Tool Name (snake_case)</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. check_order_status"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Tool Kind</label>
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none bg-white"
                >
                  <option value="http">REST HTTP API Connector</option>
                  <option value="builtin">Builtin Code Interpreter</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Description (for LLM reasoning)</label>
                <textarea
                  rows={2}
                  required
                  placeholder="Explain when and how the agent should call this tool..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                />
              </div>

              {kind === "http" && (
                <>
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Method</label>
                      <select
                        value={method}
                        onChange={(e) => setMethod(e.target.value)}
                        className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none bg-white"
                      >
                        <option value="GET">GET</option>
                        <option value="POST">POST</option>
                        <option value="PUT">PUT</option>
                        <option value="DELETE">DELETE</option>
                      </select>
                    </div>
                    <div className="col-span-2">
                      <label className="block text-xs font-medium text-slate-700 mb-1">Endpoint URL</label>
                      <input
                        type="text"
                        required
                        value={url}
                        onChange={(e) => setUrl(e.target.value)}
                        className="w-full text-xs font-mono border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Header Name</label>
                      <input
                        type="text"
                        value={headerKey}
                        onChange={(e) => setHeaderKey(e.target.value)}
                        className="w-full text-xs border border-slate-200 rounded-lg p-2 outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Header Value</label>
                      <input
                        type="text"
                        value={headerVal}
                        onChange={(e) => setHeaderVal(e.target.value)}
                        className="w-full text-xs border border-slate-200 rounded-lg p-2 outline-none"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">Secret Token (API_KEY)</label>
                    <input
                      type="password"
                      placeholder="Will be encrypted with Fernet at rest"
                      value={secretVal}
                      onChange={(e) => setSecretVal(e.target.value)}
                      className="w-full text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                    />
                  </div>
                </>
              )}

              <div className="flex items-center justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 text-xs bg-sky-600 text-white font-medium rounded-lg hover:bg-sky-700"
                >
                  Save Tool
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Test Tool Modal */}
      {testModalTool && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-lg p-6 space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              Test Tool: {testModalTool.name}
            </h3>
            <p className="text-xs text-slate-500">
              Execute a live test call with sample parameters and SSRF validation. Secrets are automatically redacted.
            </p>

            <button
              onClick={handleRunTest}
              disabled={testLoading}
              className="px-4 py-2 bg-sky-600 text-white text-xs font-medium rounded-lg hover:bg-sky-700 disabled:bg-slate-200"
            >
              {testLoading ? "Executing request..." : "Run Test Call"}
            </button>

            {testResult && (
              <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg font-mono text-xs max-h-48 overflow-y-auto">
                <div className={`font-semibold mb-1 ${testResult.success ? "text-emerald-600" : "text-red-600"}`}>
                  {testResult.success ? `Status: ${testResult.status_code || "OK"}` : "Execution Failed"}
                </div>
                <pre className="text-[11px] text-slate-700 whitespace-pre-wrap">
                  {testResult.response || testResult.error || JSON.stringify(testResult, null, 2)}
                </pre>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setTestModalTool(null)}
                className="px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
