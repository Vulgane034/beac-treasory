/** Barre de proportion. `parts` : largeurs en % et couleurs, de gauche à droite. */
export function Bar({ parts }: { parts: { pct: number; color: string }[] }) {
  return (
    <span className="flex h-2.5 w-full gap-0.5 overflow-hidden rounded bg-tint" aria-hidden="true">
      {parts
        .filter(({ pct }) => pct > 0)
        .map(({ pct, color }, index) => (
          <span key={index} className={`h-full ${color}`} style={{ width: `${pct}%` }} />
        ))}
    </span>
  );
}
