import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getLegacy, send } from "@/api/client";
import { Panel } from "@/components/primitives";
import { useMutationFeedback } from "@/hooks/useMutationFeedback";

const APPROVE_PHRASE = "APPROVE DAR QUANT ACCOUNT";
const ARM_PHRASE = "ARM DAR QUANT LIVE";

type AuthorizationState = {
  state?: string;
  account_approved?: boolean;
  account_observed?: boolean;
  disarm_reason?: string;
  armed_on_start?: boolean;
  execution_mode?: string;
  live_arming_enabled?: boolean;
};

export function ExecutionAuthorizationPanel() {
  const qc = useQueryClient();
  const [approveText, setApproveText] = useState("");
  const [armText, setArmText] = useState("");
  const approveCmd = useMutationFeedback();
  const armCmd = useMutationFeedback();
  const disarmCmd = useMutationFeedback();
  const authQ = useQuery({
    queryKey: ["execution-authorization"],
    queryFn: ({ signal }) => getLegacy<AuthorizationState>("/api/engine/authorization", signal),
    refetchInterval: 5_000,
    retry: false,
  });
  const state = authQ.data;
  const armed = state?.state === "LIVE_ARMED";
  const isLive = String(state?.execution_mode ?? "").toUpperCase() === "LIVE";

  async function refresh(): Promise<void> {
    await qc.invalidateQueries({ queryKey: ["execution-authorization"] });
    await authQ.refetch();
  }

  return (
    <Panel title="Local broker authorization — explicit approval required" accent>
      <div className="ctl-rack-group" data-testid="execution-authorization">
        <div className="ctl-rack-head">
          <strong>{armed ? "LIVE_ARMED" : (state?.state ?? "AUTHORIZATION UNKNOWN")}</strong>
          <span className={`ctl-chip ${armed ? "ctl-chip--armed" : "ctl-chip--off"}`}>
            {armed ? "ARMED" : "DISARMED"}
          </span>
          <span className="ctl-chip">mode: {state?.execution_mode ?? "UNKNOWN"}</span>
        </div>
        <p className="small">
          Account identity observed: {state?.account_observed ? "yes" : "no"} · locally approved: {state?.account_approved ? "yes" : "no"}.
          Authorization is process-local and is never restored armed after restart. This panel is accepted only from loopback and still requires the dashboard's control-plane authentication.
        </p>
        {!state?.live_arming_enabled && (
          <p className="small" role="status">LIVE arming is locked until all mandate risk controls and broker integration have passed verification. This build remains non-live.</p>
        )}
        {state?.disarm_reason && <p className="small">Last disarm reason: {state.disarm_reason}</p>}
        <div className="row">
          <input
            className="input"
            aria-label="Account approval confirmation"
            autoComplete="off"
            value={approveText}
            onChange={(event) => setApproveText(event.target.value)}
            placeholder={APPROVE_PHRASE}
          />
          <button
            className="btn"
            disabled={approveText !== APPROVE_PHRASE || approveCmd.state.running || !state?.account_observed}
            onClick={() => void approveCmd.run(async () => {
              const result = await send<{ state?: string }>("/api/engine/authorization/approve-account", { confirmation: approveText });
              setApproveText("");
              await refresh();
              return { ok: Boolean(result.state), success: Boolean(result.state), message: "Account approval request completed.", status: 200 };
            })}
          >
            Approve current account
          </button>
        </div>
        <div className="row">
          <input
            className="input"
            aria-label="Live arm confirmation"
            autoComplete="off"
            value={armText}
            onChange={(event) => setArmText(event.target.value)}
            placeholder={ARM_PHRASE}
          />
          <button
            className="btn danger"
            disabled={armText !== ARM_PHRASE || armCmd.state.running || !state?.account_approved || !isLive || !state?.live_arming_enabled || armed}
            onClick={() => void armCmd.run(async () => {
              const result = await send<{ state?: string }>("/api/engine/authorization/arm-live", { confirmation: armText });
              setArmText("");
              await refresh();
              return { ok: result.state === "LIVE_ARMED", success: result.state === "LIVE_ARMED", message: "Live arm request completed.", status: 200 };
            })}
          >
            Explicitly arm LIVE
          </button>
          <button
            className="btn danger"
            disabled={!armed || disarmCmd.state.running}
            onClick={() => void disarmCmd.run(async () => {
              const result = await send<{ state?: string }>("/api/engine/authorization/disarm", {});
              await refresh();
              return { ok: result.state !== "LIVE_ARMED", success: result.state !== "LIVE_ARMED", message: "Live authorization disarmed.", status: 200 };
            })}
          >
            Disarm now
          </button>
        </div>
        {authQ.isError && <p className="small" role="alert">Authorization state unavailable; writes remain blocked.</p>}
      </div>
    </Panel>
  );
}
