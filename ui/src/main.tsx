import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";

try {
  const saved = localStorage.getItem("elenchus-theme");
  if (saved === "light" || saved === "dark") document.documentElement.setAttribute("data-theme", saved);
} catch (_) {}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
