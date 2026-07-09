import { useEffect } from "react";
import { useDispatch } from "react-redux";
import { fetchHCPs } from "./store/hcpSlice";
import LogInteractionScreen from "./components/LogInteractionScreen";

export default function App() {
  const dispatch = useDispatch();

  useEffect(() => {
    // HCP master data is still fetched in the background so the agent
    // (chat side) can resolve names the rep mentions -- it is not exposed
    // as a manually-searchable dropdown, since this screen is AI-driven only.
    dispatch(fetchHCPs());
  }, [dispatch]);

  return (
    <div className="app-shell">
      <LogInteractionScreen />
    </div>
  );
}
