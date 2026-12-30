import type { ReactNode } from "react";

export function Loading({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="m-auto p-8 text-muted">
      {children}
    </p>
  );
}

export function Failure({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div role="alert" className="card m-auto max-w-lg text-center">
      <h2 className="text-xl font-bold">Les données ne sont pas disponibles</h2>
      <p className="mb-4 mt-2 text-muted">{error.message}</p>
      {retry ? (
        <button type="button" className="btn-primary" onClick={retry}>
          Réessayer
        </button>
      ) : null}
    </div>
  );
}
