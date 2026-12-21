import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./components/InstallAppButton";
import { App } from "./App";
import "./index.css";

if ("serviceWorker" in navigator && import.meta.env.PROD) {
  navigator.serviceWorker.register("/sw.js").catch(() => {
    // Service worker registration is optional; app still works in the browser.
  });
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
