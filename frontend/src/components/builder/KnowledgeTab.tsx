import React, { useState, useEffect } from "react";
import { Upload, FileText, Trash2, CheckCircle2, Clock, AlertTriangle } from "lucide-react";
import { getAuthToken, API_BASE } from "../../api/client";

interface KnowledgeTabProps {
  agentId: string;
}

export const KnowledgeTab: React.FC<KnowledgeTabProps> = ({ agentId }) => {
  const [sources, setSources] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchSources = async () => {
    try {
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/agents/${agentId}/knowledge`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setSources(data);
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchSources();
    const interval = setInterval(() => {
      // Poll every 3 seconds if any source is pending or processing
      fetchSources();
    }, 3000);
    return () => clearInterval(interval);
  }, [agentId]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/agents/${agentId}/knowledge`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to upload file");
      }
      await fetchSources();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (sourceId: string) => {
    if (!confirm("Are you sure you want to delete this document?")) return;
    try {
      const token = getAuthToken();
      await fetch(`${API_BASE}/knowledge/${sourceId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      setSources(sources.filter((s) => s.id !== sourceId));
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Knowledge Base (RAG)</h2>
        <p className="text-xs text-slate-500">
          Upload documents to ground your agent responses. Content is parsed, embedded with Google Gemini, and indexed into FAISS.
        </p>
      </div>

      {sources.some((s) => s.status === "ready") && (
        <div className="flex items-center gap-2 p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-800 text-xs">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>
            <strong>RAG Vector Store Active</strong> &mdash; Indexed documents are automatically queried via semantic search during chat.
          </span>
        </div>
      )}

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-600 text-xs rounded-lg">
          {error}
        </div>
      )}

      {/* Upload Dropzone */}
      <label className="border-2 border-dashed border-slate-200 hover:border-sky-400 bg-slate-50 hover:bg-sky-50/30 rounded-xl p-8 flex flex-col items-center justify-center cursor-pointer transition">
        <Upload className="w-8 h-8 text-sky-600 mb-2" />
        <span className="text-xs font-semibold text-slate-700">
          {uploading ? "Uploading & parsing..." : "Click or drag files here to upload"}
        </span>
        <span className="text-[11px] text-slate-400 mt-1">Supports PDF, DOCX, TXT, MD (Max 20MB)</span>
        <input
          type="file"
          disabled={uploading}
          accept=".pdf,.docx,.txt,.md"
          onChange={handleFileUpload}
          className="hidden"
        />
      </label>

      {/* Source List */}
      <div className="space-y-2">
        <h3 className="text-xs font-semibold text-slate-700 uppercase tracking-wider">Uploaded Documents</h3>
        {sources.length === 0 ? (
          <div className="text-xs text-slate-400 py-4 text-center border border-slate-100 rounded-lg">
            No documents uploaded yet.
          </div>
        ) : (
          sources.map((src) => (
            <div
              key={src.id}
              className="flex items-center justify-between p-3 bg-white border border-slate-200 rounded-xl shadow-xs"
            >
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center">
                  <FileText className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-800">{src.filename}</div>
                  <div className="text-[10px] text-slate-400 flex items-center gap-2 mt-0.5">
                    <span>{(src.size_bytes / 1024).toFixed(1)} KB</span>
                    <span>•</span>
                    <span>{src.chunk_count} chunks</span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3">
                {src.status === "ready" && (
                  <span className="flex items-center gap-1 text-[11px] font-medium text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">
                    <CheckCircle2 className="w-3 h-3" /> Ready
                  </span>
                )}
                {src.status === "processing" && (
                  <span className="flex items-center gap-1 text-[11px] font-medium text-amber-600 bg-amber-50 px-2 py-0.5 rounded-full">
                    <Clock className="w-3 h-3 animate-spin" /> Processing
                  </span>
                )}
                {src.status === "pending" && (
                  <span className="flex items-center gap-1 text-[11px] font-medium text-slate-500 bg-slate-100 px-2 py-0.5 rounded-full">
                    <Clock className="w-3 h-3" /> Queued
                  </span>
                )}
                {src.status === "failed" && (
                  <span className="flex items-center gap-1 text-[11px] font-medium text-red-600 bg-red-50 px-2 py-0.5 rounded-full" title={src.error || "Failed"}>
                    <AlertTriangle className="w-3 h-3" /> Failed
                  </span>
                )}

                <button
                  onClick={() => handleDelete(src.id)}
                  className="p-1 text-slate-400 hover:text-red-500 rounded transition"
                  title="Delete Document"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
