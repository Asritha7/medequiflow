import { Badge, Button, SelectField, SharedStatus } from "./components";
import { useWorkspace } from "./state/context";
import { useEffect, useState } from "react";
import type { ApiError } from "./api/client";

export function Recovery({ error, retry }: { error: ApiError; retry: () => void }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setTimeout(() => setNow(Date.now()), Math.max(0, error.retryAt - Date.now()));
    return () => clearTimeout(timer);
  }, [error]);
  return <span><SharedStatus kind="error" detail={error.message} /> <Button disabled={now < error.retryAt} onClick={retry}>Retry</Button></span>;
}

export function ConnectionControls() {
  const { workspace, state: { health, catalogue, selected } } = useWorkspace();
  return <>
    <div aria-label="Backend health" aria-live="polite">
      {health.status === "ready" ? <Badge>API reachable</Badge> : health.status === "loading"
        ? <SharedStatus kind="loading" detail="Checking API" />
        : <Recovery error={health.error} retry={() => void workspace.refresh("health")} />}
    </div>
    {catalogue.status === "loading" ? <SharedStatus kind="loading" detail="Loading synthetic profiles" /> :
      catalogue.status === "error" ? <Recovery error={catalogue.error} retry={() => void workspace.refresh("catalogue")} /> :
      !selected ? <SharedStatus kind="empty" detail="No synthetic profiles available." /> :
      <div className="profile-control"><SelectField label="Synthetic profile" value={catalogue.data.items.indexOf(selected)}
        onChange={e => workspace.select(catalogue.data.items[Number(e.target.value)])}>
        {catalogue.data.items.map((profile, index) => <option key={profile.profile + "/" + profile.revision} value={index}>
          {profile.profile} · {profile.revision}
        </option>)}
      </SelectField><small>Origin <time dateTime={selected.origin}>{selected.origin}</time></small></div>}
  </>;
}
