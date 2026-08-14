import { describe, expect, it } from "vitest";

import { CommandSessionGuard } from "@/listener/commandSession";
import {
  isWakeListeningSuspended,
  shouldDetectWake,
  transitionListenerState,
} from "@/listener/listenerState";

describe("listenerState", () => {
  it("starts in LISTENING_FOR_WAKE when enabled", () => {
    expect(transitionListenerState("IDLE", { type: "ENABLE" })).toBe(
      "LISTENING_FOR_WAKE",
    );
  });

  it("transitions wake detected to capturing command", () => {
    expect(
      transitionListenerState("LISTENING_FOR_WAKE", { type: "WAKE_DETECTED" }),
    ).toBe("CAPTURING_COMMAND");
  });

  it("transitions captured command to processing", () => {
    expect(
      transitionListenerState("CAPTURING_COMMAND", { type: "COMMAND_CAPTURED" }),
    ).toBe("PROCESSING_COMMAND");
  });

  it("transitions accepted command through execution and speaking", () => {
    let state = transitionListenerState("PROCESSING_COMMAND", {
      type: "EXECUTION_STARTED",
    });
    expect(state).toBe("EXECUTING_TASK");

    state = transitionListenerState(state, { type: "SPEAKING_STARTED" });
    expect(state).toBe("SPEAKING");

    state = transitionListenerState(state, { type: "CYCLE_COMPLETE" });
    expect(state).toBe("LISTENING_FOR_WAKE");
  });

  it("returns to listening after failure speaking completes", () => {
    let state = transitionListenerState("EXECUTING_TASK", { type: "ERROR" });
    expect(state).toBe("ERROR");
    state = transitionListenerState(state, { type: "RECOVER" });
    expect(state).toBe("LISTENING_FOR_WAKE");
  });

  it("suspends wake detection while executing or speaking", () => {
    expect(shouldDetectWake("LISTENING_FOR_WAKE")).toBe(true);
    expect(shouldDetectWake("EXECUTING_TASK")).toBe(false);
    expect(shouldDetectWake("SPEAKING")).toBe(false);
    expect(isWakeListeningSuspended("EXECUTING_TASK")).toBe(true);
    expect(isWakeListeningSuspended("SPEAKING")).toBe(true);
    expect(isWakeListeningSuspended("PROCESSING_COMMAND")).toBe(true);
  });

  it("disabling returns to idle", () => {
    expect(
      transitionListenerState("LISTENING_FOR_WAKE", { type: "DISABLE" }),
    ).toBe("IDLE");
  });
});

describe("CommandSessionGuard", () => {
  it("prevents duplicate concurrent sessions", () => {
    const guard = new CommandSessionGuard();
    const first = guard.begin();
    const second = guard.begin();
    expect(first).toBeTruthy();
    expect(second).toBeNull();
    guard.end(first!);
    expect(guard.begin()).toBeTruthy();
  });

  it("debounces wake activations", () => {
    const guard = new CommandSessionGuard();
    expect(guard.shouldAcceptWake(1000, 2000)).toBe(true);
    expect(guard.shouldAcceptWake(1500, 2000)).toBe(false);
    expect(guard.shouldAcceptWake(3500, 2000)).toBe(true);
  });

  it("rejects wake while session active", () => {
    const guard = new CommandSessionGuard();
    const sessionId = guard.begin();
    expect(guard.shouldAcceptWake(5000, 2000)).toBe(false);
    guard.end(sessionId!);
    expect(guard.shouldAcceptWake(5000, 2000)).toBe(true);
  });
});
