import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Badge, SelectField, Skeleton } from "./components";

import { Workspace } from "./state/decision";
import { CommandCentre } from "./screens/CommandCentre";
import { WorkspaceContext } from "./state/context";
import { ConnectionControls } from "./ConnectionControls";

const ShortageRadar = lazy(() => import("./screens/ShortageRadar").then(module => ({ default: module.ShortageRadar })));

const ContinuityPlanner = lazy(() => import("./screens/ContinuityPlanner").then(module => ({ default: module.ContinuityPlanner })));

const ScenarioLaboratory = lazy(() => import("./screens/ScenarioLaboratory").then(module => ({ default: module.ScenarioLaboratory })));

const ImpactEvidence = lazy(() => import("./screens/ImpactEvidence").then(module => ({ default: module.ImpactEvidence })));

export const screens = [
  { id: "command-centre", title: "Command Centre", description: "Dated opening inventory across the synthetic network.", planned: "" },
  { id: "shortage-radar", title: "Shortage Radar", description: "Demand evidence and dated shortage projections.", planned: "" },
  { id: "continuity-planner", title: "Continuity Planner", description: "ContinuityProof allocation and independent modeled assessment.", planned: "" },
  { id: "scenario-laboratory", title: "Scenario Laboratory", description: "Fixed decisions under exploratory disruptions.", planned: "" },
  { id: "impact-evidence", title: "Impact & Evidence", description: "Matched outcomes and reproducible evidence.", planned: "" }
] as const;

export function resolveScreen(hash: string) {
  return screens.find(screen => hash === "#/" + screen.id) ?? screens[0];
}

export function App() {
  const [workspace] = useState(() => new Workspace());
  useEffect(() => {
    void workspace.refresh("health");
    void workspace.refresh("catalogue");
    return () => workspace.dispose();
  }, [workspace]);
  const [screen, setScreen] = useState(() => resolveScreen(location.hash));
  const [expanded, setExpanded] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const previous = useRef(screen);
  const disclosure = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    function navigate() {
      const next = resolveScreen(location.hash);
      if (previous.current !== next) workspace.cancelScreen();
      setScreen(next);
      setExpanded(false);
    }
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, [workspace]);
  useEffect(() => {
    document.title = screen.title + " · MedEquiFlow";
    if (previous.current !== screen) heading.current?.focus();
    previous.current = screen;
  }, [screen]);

  return <WorkspaceContext.Provider value={workspace}>
    <a className="skip" href="#content" onClick={event => { event.preventDefault(); heading.current?.focus(); }}>Skip to content</a>
    <div className="workspace">
      <aside className="rail" onKeyDown={event => {
        if (expanded && event.key === "Escape") { setExpanded(false); disclosure.current?.focus(); }
      }}>
        <div className="rail-top"><div className="brand"><span className="brand-mark" aria-hidden="true">✚</span>MedEquiFlow</div>
          <button ref={disclosure} type="button" className="button menu" aria-controls="navigation" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>Menu</button>
        </div>
        <nav id="navigation" aria-label="Workspace" data-open={expanded}>
          {screens.map(item => <a key={item.id} href={"#/" + item.id} aria-current={item === screen ? "page" : undefined}
            onClick={() => { if (item === screen) { setExpanded(false); heading.current?.focus(); } }}>{item.title}</a>)}
        </nav>
        <p className="tagline">Every medicine.<br />Every community.<br />Every tomorrow.</p>
      </aside>
      <div className="stage">
        <header><Badge>Synthetic data</Badge><ConnectionControls /><SelectField label="Theme" defaultValue={document.documentElement.dataset.preference ?? "system"}
          onChange={event => window.dispatchEvent(new CustomEvent("medequiflow:appearance", { detail: event.target.value }))}>
          {["System", "Light", "Dim", "Dark"].map(name => <option key={name} value={name.toLowerCase()}>{name}</option>)}
        </SelectField></header>
        <main id="content"><h1 ref={heading} tabIndex={-1}>{screen.title}</h1><p className="lede">{screen.description}</p>
          {screen.id === "command-centre" ? <CommandCentre /> : screen.id === "shortage-radar" ?
            <Suspense fallback={<Skeleton label="Opening Shortage Radar" />}><ShortageRadar /></Suspense> : screen.id === "continuity-planner" ?
            <Suspense fallback={<Skeleton label="Opening Continuity Planner" />}><ContinuityPlanner /></Suspense> : screen.id === "scenario-laboratory" ?
            <Suspense fallback={<Skeleton label="Opening Scenario Laboratory" />}><ScenarioLaboratory /></Suspense> : <Suspense fallback={<Skeleton label="Opening Impact & Evidence" />}><ImpactEvidence /></Suspense>}
        </main>
        <footer>Simulated decision support <span aria-hidden="true">·</span> Human review pending</footer>
      </div>
    </div>
  </WorkspaceContext.Provider>;
}
