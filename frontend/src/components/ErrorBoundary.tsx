import React from 'react';

type State = { error: Error | null };

/** Keeps a crash in one view from blanking the whole app. Remount with a new `key` to reset. */
export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200 space-y-2">
          <div className="font-semibold">This section hit an error.</div>
          <div className="text-rose-300/80 break-words">{this.state.error.message}</div>
          <button
            className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-100 cursor-pointer"
            onClick={() => this.setState({ error: null })}
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
