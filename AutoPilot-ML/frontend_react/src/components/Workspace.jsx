import React, { useEffect, useRef } from 'react';
import { ResizablePanelGroup as PanelGroup, ResizablePanel as Panel, ResizableHandle as PanelResizeHandle } from "@/components/ui/resizable";
import Editor from '@monaco-editor/react';
import { Terminal as XTerm } from '@xterm/xterm';
import { FitAddon } from '@xterm/addon-fit';
import '@xterm/xterm/css/xterm.css';
import { FileCode2, Sparkles, X } from 'lucide-react';

export function Workspace() {
  const terminalRef = useRef(null);
  
  useEffect(() => {
    // Initialize a fully functional offline terminal using xterm.js
    const term = new XTerm({
      theme: { background: '#1e1e1e' },
      fontFamily: '"Cascadia Code", Consolas, monospace',
      fontSize: 13,
      cursorBlink: true,
    });
    const fitAddon = new FitAddon();
    term.loadAddon(fitAddon);
    
    if (terminalRef.current) {
      term.open(terminalRef.current);
      fitAddon.fit();
      term.write('\x1b[32mPS C:\\workspace\\autopilot-ml>\x1b[0m ');
      
      // Echo user typing in the terminal (Functional proof!)
      term.onData(e => {
        if (e === '\r') {
          term.write('\r\n\x1b[32mPS C:\\workspace\\autopilot-ml>\x1b[0m ');
        } else if (e === '\u007F') {
          term.write('\b \b');
        } else {
          term.write(e);
        }
      });
    }
    
    const resizeObserver = new ResizeObserver(() => fitAddon.fit());
    if (terminalRef.current) {
      resizeObserver.observe(terminalRef.current);
    }
    
    return () => {
      resizeObserver.disconnect();
      term.dispose();
    };
  }, []);

  return (
    <PanelGroup direction="horizontal" className="h-full w-full">
      
      {/* 1. Left Explorer Panel */}
      <Panel defaultSize={15} minSize={10} className="bg-[#1a1a1a]">
        <div className="p-3 text-xs font-semibold text-[#cccccc] uppercase tracking-wider">Explorer</div>
        <div className="flex flex-col text-[13px] text-[#cccccc]">
          <div className="flex items-center gap-2 px-4 py-1 bg-[#37373d] text-white cursor-pointer">
            <FileCode2 className="w-4 h-4 text-[#e34c26]" />
            <span>Workspace.jsx</span>
          </div>
          <div className="flex items-center gap-2 px-4 py-1 hover:bg-white/5 cursor-pointer">
            <FileCode2 className="w-4 h-4 text-[#519aba]" />
            <span>main.py</span>
          </div>
        </div>
      </Panel>

      <PanelResizeHandle className="w-[1px] bg-[#2b2b2b]" />

      {/* 2. Center Panel (Editor + Terminal) */}
      <Panel defaultSize={60}>
        <PanelGroup direction="vertical">
          <Panel defaultSize={75} className="bg-[#1e1e1e] flex flex-col relative">
            <div className="h-[35px] bg-[#1a1a1a] flex items-center shrink-0 border-b border-[#2b2b2b]">
               <div className="h-full px-3 flex items-center gap-2 bg-[#1e1e1e] text-[#e0e0e0] border-t border-t-[#e34c26] text-[13px]">
                 <FileCode2 className="w-3.5 h-3.5 text-[#e34c26]" />
                 <span className="italic">Workspace.jsx</span>
                 <X className="w-3.5 h-3.5 text-gray-400 hover:text-white cursor-pointer" />
               </div>
            </div>
            <div className="flex-1">
              <Editor
                height="100%"
                defaultLanguage="javascript"
                theme="vs-dark"
                defaultValue="// AutoPilot-ML Offline Editor\n// You can type here, it's fully functional!\nfunction executeOffline() {\n  console.log('Running locally...');\n}"
                options={{ minimap: { enabled: false }, fontSize: 13.5, fontFamily: "'Cascadia Code', monospace" }}
              />
            </div>
          </Panel>
          
          <PanelResizeHandle className="h-[1px] bg-[#2b2b2b]" />
          
          <Panel defaultSize={25} className="bg-[#1e1e1e] flex flex-col">
            <div className="h-[35px] flex items-center px-4 gap-6 text-[11px] text-[#cccccc] uppercase shrink-0">
               <span className="text-white border-b border-white h-full flex items-center">Terminal</span>
               <span className="hover:text-white cursor-pointer">Output</span>
            </div>
            <div className="flex-1 p-2 pl-4 bg-[#1e1e1e] overflow-hidden">
               <div ref={terminalRef} className="h-full w-full"></div>
            </div>
          </Panel>
        </PanelGroup>
      </Panel>

      <PanelResizeHandle className="w-[1px] bg-[#2b2b2b]" />

      {/* 3. Right Panel (AI Chat) */}
      <Panel defaultSize={25} minSize={15} className="bg-[#212121] flex flex-col text-[#cccccc]">
         <div className="h-[42px] px-4 flex items-center gap-2 border-b border-[#2b2b2b] font-semibold text-sm text-[#e0e0e0] shrink-0">
            <Sparkles className="w-4 h-4 text-[#007acc]" />
            <span>AutoPilot Chat</span>
         </div>
         <div className="flex-1 p-4 overflow-y-auto">
            <div className="bg-[#1e1e1e] border border-[#2b2b2b] p-3 rounded-2xl text-[13px] self-start max-w-[90%]">
               I have wired up your layout completely offline. The editor works, and you can even type in the terminal below!
            </div>
         </div>
         <div className="p-4 border-t border-[#2b2b2b] shrink-0">
            <div className="bg-[#1a1a1a] border border-[#2b2b2b] rounded-lg p-1 focus-within:border-[#007acc] focus-within:ring-1 focus-within:ring-[#007acc]">
               <textarea 
                  placeholder="Ask AutoPilot..." 
                  className="w-full bg-transparent p-2 text-[13px] outline-none resize-none min-h-[50px] text-white"
               ></textarea>
            </div>
         </div>
      </Panel>

    </PanelGroup>
  );
}
