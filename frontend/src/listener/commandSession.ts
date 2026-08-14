/** Prevents duplicate concurrent command executions from overlapping wake events. */

export class CommandSessionGuard {
  private _activeSessionId: string | null = null;
  private _lastWakeAt = 0;

  get activeSessionId(): string | null {
    return this._activeSessionId;
  }

  /** Begin a command session. Returns null if one is already active. */
  begin(): string | null {
    if (this._activeSessionId !== null) {
      return null;
    }
    const sessionId = crypto.randomUUID();
    this._activeSessionId = sessionId;
    return sessionId;
  }

  isActive(sessionId: string): boolean {
    return this._activeSessionId === sessionId;
  }

  end(sessionId: string): void {
    if (this._activeSessionId === sessionId) {
      this._activeSessionId = null;
    }
  }

  /** Debounce wake activations to avoid duplicate triggers. */
  shouldAcceptWake(now: number, debounceMs: number): boolean {
    if (this._activeSessionId !== null) {
      return false;
    }
    if (this._lastWakeAt !== 0 && now - this._lastWakeAt < debounceMs) {
      return false;
    }
    this._lastWakeAt = now;
    return true;
  }

  resetWakeDebounce(): void {
    this._lastWakeAt = 0;
  }
}
