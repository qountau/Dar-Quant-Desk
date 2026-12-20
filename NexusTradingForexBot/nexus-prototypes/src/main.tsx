import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { loadMarketData, useMarket } from "./market";
import { useAgents } from "./agents";
import "./styles.css";

async function boot() {
  await loadMarketData();
  await useAgents.getState().load();

  // Animation loops — FAST, motion responds to real market conditions & recorded events.
  const marketTimer = setInterval(() => {
    if (useMarket.getState().motionOn) useMarket.getState().tick();
  }, 620);
  const agentTimer = setInterval(() => {
    const s = useAgents.getState();
    if (s.playing && useMarket.getState().motionOn) s.step();
  }, 1300);
  const liveTimer = setInterval(() => void useMarket.getState().tryLiveRefresh(), 90_000);
  const timers = { marketTimer, agentTimer, liveTimer };
  void timers;
}

void boot();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
