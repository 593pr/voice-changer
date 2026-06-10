import { useCallback } from "react";
import { useAppContext } from "../providers/AppProvider";

export function useSettings() {
  const { state, updateSetting } = useAppContext();
  const { serverInfo } = state;

  const setSetting = useCallback(
    (key: string, val: string | number | boolean) => {
      updateSetting(key, val);
    },
    [updateSetting]
  );

  return { serverInfo, setSetting };
}
