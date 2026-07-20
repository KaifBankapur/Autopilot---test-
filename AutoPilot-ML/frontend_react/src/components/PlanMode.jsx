import React, { useState, useRef, useEffect } from 'react';
import { Loader2, CheckCircle2, Square, FileText, ChevronLeft, ChevronRight, ArrowUp, ChevronDown } from 'lucide-react';
import Editor from '@monaco-editor/react';

export function PlanMode() {
  const [activeTab, setActiveTab] = useState('plan');
  
  // Backend Integration State
  const [inputValue, setInputValue] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [planMarkdown, setPlanMarkdown] = useState("");
  const [editorCode, setEditorCode] = useState("// Waiting for execution...\n");
  const [status, setStatus] = useState("idle"); // idle, planning, waiting_approval, executing, success, error
  const [socket, setSocket] = useState(null);

  const chatEndRef = useRef(null);

  // Auto-scroll chat
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  const handleSend = () => {
    if (!inputValue.trim() || (status !== 'idle' && status !== 'success' && status !== 'error')) return;
    
    const newChat = [...chatHistory, { role: 'user', content: inputValue }];
    setChatHistory(newChat);
    const requestText = inputValue;
    setInputValue("");
    setStatus('planning');
    setPlanMarkdown("");
    setEditorCode("// Waiting for execution...\n");
    
    // Add an empty agent message to stream into
    setChatHistory([...newChat, { role: 'agent', content: '' }]);

    const newClientId = Math.random().toString(36).substring(7);
    const ws = new WebSocket(`ws://127.0.0.1:8000/ws/build/${newClientId}`);
    setSocket(ws);
    
    let currentAgentMessage = "";
    
    ws.onopen = () => {
      ws.send(JSON.stringify({ user_request: requestText, mode: "agent" }));
    };
    
    ws.onmessage = (event) => {
      const msg = event.data;
      if (msg.startsWith("LLM_STREAM|")) {
        const chunk = msg.substring(11);
        currentAgentMessage += chunk;
        setChatHistory(prev => {
          const newHistory = [...prev];
          newHistory[newHistory.length - 1].content = currentAgentMessage;
          return newHistory;
        });
      } else if (msg.startsWith("PLAN_READY|")) {
        setPlanMarkdown(msg.substring(11));
        setStatus('waiting_approval');
        setActiveTab('plan');
      } else if (msg.startsWith("STATUS:")) {
        // We could show this in the UI
      } else if (msg.startsWith("FILE_STREAM|")) {
        const parts = msg.split('|');
        if (parts.length >= 3) {
          const chunk = parts.slice(2).join('|');
          setEditorCode(prev => prev + chunk);
          setActiveTab('diff');
        }
      } else if (msg.startsWith("SUCCESS|")) {
        setStatus('success');
      } else if (msg.startsWith("ERROR:")) {
        setStatus('error');
        setChatHistory(prev => [...prev, { role: 'system', content: msg }]);
      }
    };
    
    ws.onclose = () => {
      if (status === 'planning' || status === 'executing') {
         setStatus('error');
      }
    };
  };

  const handleApprove = () => {
    if (socket && status === 'waiting_approval') {
      socket.send("APPROVE");
      setStatus('executing');
      setActiveTab('diff');
      setEditorCode("// Execution started. Streaming changes...\n\n");
    }
  };

  return (
    <div className="flex flex-col h-full w-full bg-[var(--bg-canvas)] text-[var(--text-primary)] font-sans antialiased overflow-hidden">
      {/* Top bar */}
      <div className="h-[32px] flex items-center justify-center border-b border-[var(--border-subtle)] shrink-0 bg-[var(--bg-canvas)] px-4 z-10 relative">
        <div className="absolute left-4 flex gap-2">
          <div className="w-3 h-3 rounded-full bg-[#ED6A5E] shadow-sm"></div>
          <div className="w-3 h-3 rounded-full bg-[#F4BF4F] shadow-sm"></div>
          <div className="w-3 h-3 rounded-full bg-[#61C554] shadow-sm"></div>
        </div>
        <div className="text-[13px] font-medium text-[var(--text-secondary)] tracking-wide">
          AutoPilot-ML Agents
        </div>
      </div>

      {/* 3-panel workspace using exact pixel sizes via flexbox */}
      <div className="flex-1 flex w-full h-full min-h-0">
        
        {/* Left Panel: Sidebar (Task Queue) */}
        <div className="w-[275px] flex flex-col bg-[var(--bg-canvas)] border-r border-[var(--border-subtle)] shrink-0 z-10">
          <div className="p-4 flex flex-col gap-4 border-b border-[var(--border-subtle)]">
            <div className="text-[11px] font-semibold text-[var(--text-tertiary)] uppercase tracking-[0.4px]">
              Multi-Workspace Agents
            </div>
            
            <div className="flex flex-col gap-[2px]">
              {/* Dynamic Task Status */}
              <div className="group flex items-start gap-3 p-[10px] px-4 -mx-4 cursor-pointer bg-[rgba(255,255,255,0.04)] rounded-md transition-colors">
                {status === 'planning' || status === 'executing' ? (
                  <Loader2 className="w-4 h-4 mt-[3px] text-[var(--text-primary)] animate-spin shrink-0" />
                ) : status === 'success' ? (
                  <CheckCircle2 className="w-4 h-4 mt-[3px] text-[var(--diff-added)] shrink-0" />
                ) : status === 'waiting_approval' ? (
                  <Square className="w-4 h-4 mt-[3px] text-[var(--accent)] shrink-0" />
                ) : (
                  <Square className="w-4 h-4 mt-[3px] text-[var(--text-tertiary)] shrink-0" />
                )}
                
                <div className="flex flex-col flex-1 min-w-0">
                  <div className="text-[13px] font-medium text-[var(--text-primary)] truncate">
                    Current Task
                  </div>
                  <div className="text-[12px] font-normal text-[var(--text-tertiary)] truncate">
                    {status === 'idle' && "Idle"}
                    {status === 'planning' && "Planner Active (Local)"}
                    {status === 'waiting_approval' && "Ready for Review"}
                    {status === 'executing' && "Executor Active (Local)"}
                    {status === 'success' && "Done"}
                    {status === 'error' && "Failed"}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Middle Panel: Agent Chat */}
        <div className="w-[410px] flex flex-col bg-[var(--bg-canvas)] border-r border-[var(--border-subtle)] shrink-0 z-10 relative shadow-[10px_0_20px_-10px_rgba(0,0,0,0.5)]">
          {/* Header */}
          <div className="h-[48px] px-4 flex items-center justify-between border-b border-[var(--border-subtle)] shrink-0">
            <div className="text-[15px] font-semibold text-[var(--text-primary)]">
              Plan Mission Control
            </div>
            <div className="flex items-center gap-1 bg-[var(--accent-tint-bg)] px-2 py-1.5 rounded text-[11px] font-medium text-white shadow-sm">
              Plan <ChevronDown className="w-3 h-3 ml-1 opacity-80" />
            </div>
          </div>
          
          {/* Chat content */}
          <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-6 text-[13px] text-[var(--text-secondary)] leading-relaxed">
            
            {chatHistory.length === 0 && (
              <div className="flex flex-col items-center justify-center h-full text-[var(--text-tertiary)] gap-2">
                <FileText className="w-8 h-8 opacity-50" />
                <p>Enter a prompt below to trigger the Planner agent.</p>
              </div>
            )}

            {chatHistory.map((msg, i) => (
              <div key={i} className={`flex flex-col gap-2 ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                {msg.role === 'user' ? (
                  <div className="bg-[var(--bg-surface)] border border-[var(--border-subtle)] rounded-lg p-3 text-[var(--text-primary)] shadow-sm max-w-[90%]">
                    {msg.content}
                  </div>
                ) : msg.role === 'system' ? (
                  <div className="text-red-400 font-mono text-[12px] bg-red-900/20 p-2 rounded">
                    {msg.content}
                  </div>
                ) : (
                  <div className="flex flex-col gap-2 w-full">
                    <div className="flex items-center gap-2 text-[var(--text-tertiary)]">
                      <Loader2 className={`w-3 h-3 ${status === 'planning' && i === chatHistory.length - 1 ? 'animate-spin' : 'hidden'}`} />
                      <span className="font-medium text-[12px] uppercase tracking-wide">AutoPilot-ML</span>
                    </div>
                    <div className="pl-[22px] border-l-2 border-[var(--border-subtle)] ml-1 text-[13px] text-[var(--text-secondary)] leading-[1.6] whitespace-pre-wrap">
                      {msg.content}
                    </div>
                  </div>
                )}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>

          {/* Input Bar */}
          <div className="p-4 shrink-0 bg-[var(--bg-canvas)] border-t border-[var(--border-subtle)]">
            <div className="flex flex-wrap gap-2 mb-2 px-1">
                <div className="flex items-center gap-1.5 bg-[#323B41] border border-[#404c55] rounded-md px-2 py-1 shadow-sm cursor-pointer hover:brightness-110">
                    <span className="text-[11.5px] font-medium text-[var(--text-primary)] tracking-wide">@workspace</span>
                </div>
                <div className="flex items-center gap-1 bg-[#2E2D2A] border border-[#3b3a37] rounded-md px-2 py-1 shadow-sm cursor-pointer hover:brightness-110">
                    <span className="text-[11.5px] font-medium text-[var(--text-primary)] tracking-wide">/local-mode</span>
                </div>
            </div>

            <div className={`bg-[var(--bg-surface)] border border-[var(--border-subtle)] rounded-lg p-2.5 flex flex-col gap-2 shadow-sm transition-colors ${status === 'idle' ? 'focus-within:border-[var(--text-tertiary)]' : 'opacity-70'}`}>
              <textarea 
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); } }}
                disabled={status !== 'idle' && status !== 'success' && status !== 'error'}
                placeholder="Give the agent a task..." 
                className="w-full bg-transparent px-1 text-[13px] text-[var(--text-primary)] outline-none resize-none min-h-[44px] placeholder-[var(--text-tertiary)]"
              ></textarea>
              <div className="flex justify-between items-center px-1">
                <div className="flex items-center gap-3 text-[var(--text-tertiary)]">
                  <FileText className="w-4 h-4 cursor-pointer hover:text-[var(--text-primary)] transition-colors" />
                </div>
                <button 
                  onClick={handleSend}
                  disabled={status !== 'idle' && status !== 'success' && status !== 'error'}
                  className="w-[26px] h-[26px] rounded-full bg-[var(--accent)] flex items-center justify-center text-[#FFFFFF] hover:brightness-110 transition-all shadow-[0_2px_8px_rgba(192,133,50,0.3)] disabled:opacity-50"
                >
                  <ArrowUp className="w-3 h-3" />
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Panel: Document/Diff Viewer */}
        <div className="flex-1 flex flex-col bg-[var(--bg-surface)] relative overflow-hidden">
          {/* Header */}
          <div className="h-[48px] px-5 flex items-center justify-between border-b border-[var(--border-subtle)] shrink-0 bg-[var(--bg-canvas)] z-10 shadow-sm">
            <div className="flex items-center gap-6 text-[13px] font-medium text-[var(--text-tertiary)] h-full">
              <div 
                className={`h-full flex items-center border-b-[2px] cursor-pointer px-1 transition-colors ${activeTab === 'plan' ? 'border-[var(--text-primary)] text-[var(--text-primary)]' : 'border-transparent hover:text-[var(--text-primary)]'}`}
                onClick={() => setActiveTab('plan')}
              >
                Plan Document
              </div>
              <div 
                className={`h-full flex items-center border-b-[2px] cursor-pointer px-1 transition-colors ${activeTab === 'diff' ? 'border-[var(--text-primary)] text-[var(--text-primary)]' : 'border-transparent hover:text-[var(--text-primary)]'}`}
                onClick={() => setActiveTab('diff')}
              >
                Diff Viewer
              </div>
            </div>
            <div className="flex items-center gap-4">
              <button 
                onClick={handleApprove}
                disabled={status !== 'waiting_approval'}
                className={`px-[16px] py-[7px] rounded-[6px] text-[13px] font-medium transition-all shadow-[0_2px_10px_rgba(192,133,50,0.2)] ${status === 'waiting_approval' ? 'bg-[var(--accent)] text-[#FFFFFF] hover:brightness-110 cursor-pointer animate-pulse' : 'bg-[var(--bg-canvas)] text-[var(--text-tertiary)] border border-[var(--border-subtle)] opacity-50 cursor-not-allowed'}`}
              >
                {status === 'executing' ? 'Executing...' : 'Continue'}
              </button>
            </div>
          </div>
          
          {/* Editor/Viewer Content */}
          <div className="flex-1 overflow-hidden relative bg-[var(--bg-surface)]">
             {activeTab === 'plan' ? (
                <div className="absolute inset-0 p-10 overflow-y-auto">
                  <h1 className="text-[24px] font-bold text-[var(--text-primary)] mb-6 tracking-tight">Implementation Plan</h1>
                  <div className="text-[14px] text-[var(--text-secondary)] leading-[1.65] max-w-3xl flex flex-col gap-4">
                    {planMarkdown ? (
                      <pre className="whitespace-pre-wrap font-sans">{planMarkdown}</pre>
                    ) : (
                      <div className="flex items-center justify-center h-40 text-[var(--text-tertiary)] italic">
                        {status === 'planning' ? "Agent is currently reasoning and drafting the plan..." : "No active plan. Send a prompt to begin."}
                      </div>
                    )}
                  </div>
                </div>
             ) : (
                <Editor
                  height="100%"
                  defaultLanguage="python"
                  theme="vs-dark"
                  value={editorCode}
                  options={{ minimap: { enabled: false }, fontSize: 13, fontFamily: '"SF Mono", "JetBrains Mono", ui-monospace, monospace' }}
                />
             )}
          </div>
        </div>

      </div>
    </div>
  );
}
