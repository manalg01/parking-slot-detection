import Dashboard from "./Dashboard.jsx";
import EntryDisplay from "./EntryDisplay.jsx";

// Two screens, no router needed: "/" is the dashboard, "/display" the lot-gate screen.
export default function App() {
  return window.location.pathname.replace(/\/$/, "") === "/display" ? <EntryDisplay /> : <Dashboard />;
}
