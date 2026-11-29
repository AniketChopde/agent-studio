import React from "react";
import { Bot, LogOut } from "lucide-react";
import { clearAuthToken } from "../../api/client";
import { useNavigate } from "react-router-dom";

export const Header: React.FC = () => {
  const navigate = useNavigate();

  const handleLogout = () => {
    clearAuthToken();
    navigate("/login");
  };

  return (
    <header className="h-14 border-b border-slate-200 bg-white px-4 flex items-center justify-between z-10">
      <div className="flex items-center gap-2">
        <div className="w-8 h-8 rounded-lg bg-sky-600 flex items-center justify-center text-white">
          <Bot className="w-5 h-5" />
        </div>
        <div>
          <span className="font-semibold text-slate-900 tracking-tight">Agent Studio</span>
          <span className="ml-2 text-xs font-medium px-2 py-0.5 rounded bg-sky-100 text-sky-700">Gemini Edition</span>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-xs text-slate-500">admin@agentstudio.local</span>
        <button
          onClick={handleLogout}
          className="p-1.5 text-slate-500 hover:text-slate-800 hover:bg-slate-100 rounded-md transition"
          title="Sign out"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
};
