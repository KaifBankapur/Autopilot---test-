import React from "react";
import { Workspace } from "./components/Workspace";
import { PlanMode } from "./components/PlanMode";

export default function App() {
  return (
    <div
      data-testid="root-layout"
      className="h-screen w-full flex flex-col md:flex-row bg-[#1e1e1e] overflow-hidden text-white"
    >
      {/* 1. The Outer Sidebar (Activity Bar) */}
      <div className="w-[50px] bg-[#181818] border-r border-[#2b2b2b] flex-shrink-0 flex items-center justify-center text-xs text-gray-500">
         Sidebar
      </div>

      {/* 2. The Main Content Area (This replaces their <Outlet />) */}
      <div className="flex flex-col w-full min-w-0 h-[calc(100%-50px)] md:h-full">
        <div
          id="root-outlet"
          className="flex-1 relative overflow-hidden"
        >
          {/* We mount the fully functional Plan Mode view here! */}
          <PlanMode />
        </div>
      </div>
    </div>
  );
}
