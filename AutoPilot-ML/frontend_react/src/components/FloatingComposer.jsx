import { ComposerPrimitive } from "@assistant-ui/react";
import { ArrowUpIcon, PaperclipIcon } from "lucide-react";

export function FloatingComposer() {
  return (
    <div className="fixed bottom-6 left-1/2 z-40 w-full max-w-md -translate-x-1/2">
      <ComposerPrimitive.Root
        className="rounded-xl border bg-background/80 shadow-lg backdrop-blur-sm flex flex-col focus-within:ring-2 focus-within:ring-primary/50 transition-all"
      >
        <ComposerPrimitive.Input
          asChild
          unstable_focusOnRunStart={false}
          unstable_focusOnScrollToBottom={false}
        >
          <textarea
            placeholder="Ask AutoPilot to edit code (Ctrl+K)..."
            className="w-full resize-none bg-transparent px-4 py-3 text-sm focus:outline-none placeholder:text-muted-foreground"
            rows={1}
          />
        </ComposerPrimitive.Input>
        
        <div className="flex items-center justify-between px-3 pb-2 pt-1 border-t border-border/50">
          <div className="flex items-center gap-2">
            <ComposerPrimitive.AddAttachment className="flex size-7 items-center justify-center rounded-md text-muted-foreground hover:bg-muted transition-colors">
              <PaperclipIcon className="size-4" />
            </ComposerPrimitive.AddAttachment>
          </div>
          
          <ComposerPrimitive.Send className="flex h-8 items-center justify-center gap-2 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground disabled:opacity-50 transition-colors hover:bg-primary/90">
            <span>Generate</span>
            <ArrowUpIcon className="size-3.5" />
          </ComposerPrimitive.Send>
        </div>
      </ComposerPrimitive.Root>
    </div>
  );
}
