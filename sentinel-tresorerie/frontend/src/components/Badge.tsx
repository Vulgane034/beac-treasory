const TONES = {
  met: { mark: "✓ ", tone: "bg-[#c4f0dc] text-[#06402c]" },
  near: { mark: "! ", tone: "bg-[#ffe3b0] text-[#4a3000]" },
  breach: { mark: "✕ ", tone: "bg-[#ffd9d4] text-[#7a1018]" },
  neutral: { mark: "", tone: "bg-tint text-ink" },
};

/** Situation face à une norme. Le signe double la couleur. */
export function Badge({ level, children }: { level: keyof typeof TONES; children: string }) {
  const { mark, tone } = TONES[level];
  return (
    <span className={`whitespace-nowrap rounded-md px-2 py-0.5 text-sm font-semibold ${tone}`}>
      {mark}
      {children}
    </span>
  );
}
