import React, { useState, useEffect } from "react";
import { CheckCircle2, History, Key, Code, RotateCcw, Copy, Check, ExternalLink, Globe } from "lucide-react";
import { getAuthToken, API_BASE } from "../../api/client";
import type { Agent, AgentConfig } from "../../types/agent";

interface PublishTabProps {
  agent: Agent;
  config: AgentConfig;
  onRefreshAgent: () => void;
}

export const PublishTab: React.FC<PublishTabProps> = ({ agent, config: _config, onRefreshAgent }) => {
  const [versions, setVersions] = useState<any[]>([]);
  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [publishing, setPublishing] = useState(false);
  const [publishNote, setPublishNote] = useState("Release v" + ((versions[0]?.version_no || 0) + 1));
  const [newKeyModal, setNewKeyModal] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);

  const deployedAppUrl = `${window.location.origin}/chat/${agent.slug}`;

  const fetchVersionsAndKeys = async () => {
    const token = getAuthToken();
    try {
      const vRes = await fetch(`${API_BASE}/agents/${agent.id}/versions`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (vRes.ok) setVersions(await vRes.json());

      const kRes = await fetch(`${API_BASE}/agents/${agent.id}/keys`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (kRes.ok) setApiKeys(await kRes.json());
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchVersionsAndKeys();
  }, [agent.id]);

  const handlePublish = async () => {
    setPublishing(true);
    const token = getAuthToken();
    try {
      const res = await fetch(`${API_BASE}/agents/${agent.id}/publish`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ note: publishNote }),
      });
      if (res.ok) {
        await fetchVersionsAndKeys();
        onRefreshAgent();
        alert("Agent published successfully!");
      } else {
        const err = await res.json().catch(() => ({}));
        alert(err.detail || "Failed to publish agent.");
      }
    } catch (e: any) {
      alert(e.message);
    } finally {
      setPublishing(false);
    }
  };

  const handleRollback = async (versionNo: number) => {
    if (!confirm(`Are you sure you want to rollback to Version ${versionNo}?`)) return;
    const token = getAuthToken();
    try {
      const res = await fetch(`${API_BASE}/agents/${agent.id}/rollback/${versionNo}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        await fetchVersionsAndKeys();
        onRefreshAgent();
        alert(`Rolled back to version ${versionNo}`);
      }
    } catch (e: any) {
      alert(e.message);
    }
  };

  const handleCreateKey = async () => {
    const token = getAuthToken();
    try {
      const res = await fetch(`${API_BASE}/agents/${agent.id}/keys`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ name: "Production Web Key" }),
      });
      if (res.ok) {
        const data = await res.json();
        setNewKeyModal(data.full_key);
        fetchVersionsAndKeys();
      }
    } catch (e: any) {
      alert(e.message);
    }
  };

  const handleRevokeKey = async (keyId: string) => {
    if (!confirm("Revoke this API key immediately?")) return;
    const token = getAuthToken();
    await fetch(`${API_BASE}/agents/${agent.id}/keys/${keyId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    fetchVersionsAndKeys();
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const widgetSnippet = `<script 
  src="${window.location.origin}/widget.js" 
  data-agent="${agent.slug}" 
  data-api-key="${apiKeys[0]?.prefix || "YOUR_API_KEY"}">
</script>`;

  return (
    <div className="space-y-8 max-w-3xl">
      {/* 1. Validation Checklist & Publish Header */}
      <div className="bg-white p-5 border border-slate-200 rounded-xl shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Publish Version</h3>
            <p className="text-xs text-slate-500">
              Create an immutable snapshot of instructions, models, tools, and flows.
            </p>
            <input
              type="text"
              value={publishNote}
              onChange={(e) => setPublishNote(e.target.value)}
              placeholder="Release note..."
              className="mt-2 text-xs border border-slate-200 rounded px-2 py-1 outline-none w-64"
            />
          </div>
          <button
            onClick={handlePublish}
            disabled={publishing}
            className="px-4 py-2 bg-sky-600 hover:bg-sky-700 text-white text-xs font-medium rounded-lg shadow-sm transition disabled:bg-slate-200"
          >
            {publishing ? "Publishing..." : "Publish Version"}
          </button>
        </div>

        <div className="pt-2 border-t border-slate-100 flex items-center gap-6 text-xs text-slate-600">
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            <span>Instructions defined</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            <span>Model tier validated</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            <span>Immutable slug: <code className="text-sky-700">{agent.slug}</code></span>
          </div>
        </div>
      </div>

      {/* 1.5 Deployed App Link */}
      <div className="bg-white p-5 border border-slate-200 rounded-xl shadow-xs space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Globe className="w-4 h-4 text-sky-600" />
            <h3 className="text-sm font-semibold text-slate-900">Deployed App Link</h3>
            {agent.published_version_id ? (
              <span className="inline-flex items-center gap-1 text-[10px] bg-emerald-50 text-emerald-700 font-medium px-2 py-0.5 rounded-full border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                Live
              </span>
            ) : (
              <span className="text-[10px] bg-slate-100 text-slate-500 font-medium px-2 py-0.5 rounded-full">
                Not Published
              </span>
            )}
          </div>

          {agent.published_version_id && (
            <a
              href={deployedAppUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium rounded-lg transition shadow-xs"
            >
              <span>Open Deployed App</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>

        {agent.published_version_id ? (
          <div className="flex items-center gap-2">
            <input
              type="text"
              readOnly
              value={deployedAppUrl}
              onClick={(e) => (e.target as HTMLInputElement).select()}
              className="flex-1 px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs font-mono text-slate-700 outline-none"
            />
            <button
              onClick={() => {
                navigator.clipboard.writeText(deployedAppUrl);
                setCopiedLink(true);
                setTimeout(() => setCopiedLink(false), 2000);
              }}
              className="flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-lg transition"
            >
              {copiedLink ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-600" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>Copy Link</span>
                </>
              )}
            </button>
          </div>
        ) : (
          <p className="text-xs text-slate-500">
            Click <strong>Publish Version</strong> above to deploy this agent and generate a shareable public app link.
          </p>
        )}
      </div>

      {/* 2. Version History & Rollback */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-sky-600" />
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700">Version History</h3>
        </div>

        {versions.length === 0 ? (
          <div className="text-xs text-slate-400 py-6 text-center border border-slate-100 rounded-xl bg-white">
            No versions published yet. Click "Publish Version" above to deploy your first version.
          </div>
        ) : (
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden divide-y divide-slate-100">
            {versions.map((v) => {
              const isCurrent = v.id === agent.published_version_id;
              return (
                <div key={v.id} className="p-3.5 flex items-center justify-between text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-800">Version {v.version_no}</span>
                      {isCurrent && (
                        <span className="text-[10px] bg-emerald-50 text-emerald-700 font-medium px-2 py-0.5 rounded-full">
                          Live Active Version
                        </span>
                      )}
                    </div>
                    <div className="text-slate-500 text-[11px] mt-0.5">{v.note || "No release notes"}</div>
                  </div>

                  {!isCurrent && (
                    <button
                      onClick={() => handleRollback(v.version_no)}
                      className="flex items-center gap-1 px-2.5 py-1 text-slate-600 hover:text-sky-600 hover:bg-slate-50 rounded-lg border border-slate-200 transition"
                    >
                      <RotateCcw className="w-3 h-3" />
                      <span>Rollback</span>
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 3. API Keys Management */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Key className="w-4 h-4 text-sky-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700">API Keys</h3>
          </div>
          <button
            onClick={handleCreateKey}
            className="text-xs font-medium text-sky-600 hover:underline"
          >
            + Generate Key
          </button>
        </div>

        {apiKeys.length === 0 ? (
          <div className="text-xs text-slate-400 py-6 text-center border border-slate-100 rounded-xl bg-white">
            No API keys generated yet.
          </div>
        ) : (
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden divide-y divide-slate-100">
            {apiKeys.map((k) => (
              <div key={k.id} className="p-3.5 flex items-center justify-between text-xs">
                <div>
                  <div className="font-medium text-slate-800">{k.name}</div>
                  <div className="text-[11px] font-mono text-slate-400 mt-0.5">{k.prefix}••••••••••••</div>
                </div>
                {!k.revoked_at ? (
                  <button
                    onClick={() => handleRevokeKey(k.id)}
                    className="text-xs text-red-500 hover:underline"
                  >
                    Revoke
                  </button>
                ) : (
                  <span className="text-[10px] text-slate-400">Revoked</span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 4. Embeddable Widget Snippet */}
      <div className="bg-slate-50 border border-slate-200 rounded-xl p-5 space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Code className="w-4 h-4 text-sky-600" />
            <span className="text-xs font-semibold text-slate-800">Embed Web Chat Widget</span>
          </div>
          <button
            onClick={() => copyToClipboard(widgetSnippet)}
            className="flex items-center gap-1 text-xs text-sky-600 hover:underline"
          >
            {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copied ? "Copied" : "Copy Snippet"}</span>
          </button>
        </div>
        <p className="text-[11px] text-slate-500">
          Paste this snippet into your website before the closing <code className="text-slate-700">&lt;/body&gt;</code> tag.
        </p>
        <pre className="p-3 bg-white border border-slate-200 rounded-lg text-xs font-mono text-slate-700 overflow-x-auto">
          {widgetSnippet}
        </pre>
      </div>

      {/* New Key Modal */}
      {newKeyModal && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6 space-y-4">
            <h3 className="text-base font-semibold text-slate-900">New API Key Generated</h3>
            <p className="text-xs text-slate-500">
              Please copy this key now. For your security, it will not be shown again.
            </p>
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg font-mono text-xs text-slate-800 break-all select-all">
              {newKeyModal}
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => copyToClipboard(newKeyModal)}
                className="px-3 py-1.5 text-xs bg-sky-600 text-white rounded-lg hover:bg-sky-700"
              >
                Copy Key
              </button>
              <button
                onClick={() => setNewKeyModal(null)}
                className="px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
