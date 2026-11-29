import React, { useState } from "react";
import { ChevronDown, ChevronRight, Activity, Clock, Zap } from "lucide-react";

interface TracePanelProps {
  latency_ms?: number;
  tokens?: number;
  steps?: any[];
}

export const TracePanel: React.FC<TracePanelProps> = ({ latency_ms, tokens, steps }) => {
  const [expanded, setExpanded] = useState(false);

  if (!latency_ms && !tokens && (!steps || steps.length === 0)) {
    return null;
  }

  return (
    <div className="mt-2 text-xs border border-slate-200 rounded-lg overflow-hidden bg-slate-50">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-3 py-1.5 flex items-center justify-between text-slate-600 hover:bg-slate-100 transition"
      >
        <div className="flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-sky-600" />
          <span className="font-medium text-slate-700">Execution Trace</span>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-slate-500">
          {latency_ms !== undefined && (
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {latency_ms}ms
            </span>
          )}
          {tokens !== undefined && (
            <span className="flex items-center gap-1">
              <Zap className="w-3 h-3 text-amber-500" />
              {tokens} tokens
            </span>
          )}
          {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
        </div>
      </button>

      {expanded && (
        <div className="p-3 border-t border-slate-200 bg-white space-y-2">
          {steps && steps.length > 0 ? (
            steps.map((st, i) => (
              <div key={i} className="p-2 border border-slate-100 rounded bg-slate-50 font-mono text-[11px]">
                <div className="flex items-center justify-between font-semibold text-slate-700">
                  <span>{st.type}: {st.name}</span>
                  <span className="text-slate-400">{st.duration_ms}ms</span>
                </div>
                {st.output && (
                  <div className="mt-1 text-slate-500 truncate">
                    {typeof st.output === "string" ? st.output : JSON.stringify(st.output)}
                  </div>
                )}
              </div>
            ))
          ) : (
            <div className="font-mono text-[11px] text-slate-500">
              <div>Provider: Google Gemini</div>
              <div>Turn duration: {latency_ms}ms</div>
              <div>Estimated Tokens: {tokens}</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
