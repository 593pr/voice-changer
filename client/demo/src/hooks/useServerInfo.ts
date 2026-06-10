import { useAppContext } from "../providers/AppProvider";

export function useServerInfo() {
  const { state } = useAppContext();
  return state.serverInfo;
}
