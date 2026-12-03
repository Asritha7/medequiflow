import { createContext, useContext, useSyncExternalStore } from "react";
import { Workspace } from "./decision";

export const WorkspaceContext = createContext<Workspace | null>(null);
export function useWorkspace() {
  const workspace = useContext(WorkspaceContext);
  if (!workspace) throw new Error("Workspace provider required.");
  return { workspace, state: useSyncExternalStore(workspace.subscribe, workspace.snapshot) };
}
