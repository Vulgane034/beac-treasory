import { useGroup } from "../features/group";
import type { Maturity } from "../services/api";
import { amount, date } from "../services/format";
import { categoryLabel } from "../services/labels";

export function MaturityList({ items, empty }: { items: Maturity[]; empty: string }) {
  const { nameOf } = useGroup();
  if (items.length === 0) return <p className="text-muted">{empty}</p>;
  return (
    <ul>
      {items.map((item) => (
        <li
          key={item.flow_id}
          className="flex items-baseline gap-2 border-t border-line py-1.5 text-sm first:border-0 xl:gap-3 xl:text-[15px]"
        >
          <span className="w-12 flex-none xl:w-14 text-muted">{date(item.flow_date, "short")}</span>
          <span className="min-w-0 flex-1 leading-snug">
            {categoryLabel(item.category)}
            <span className="text-muted">, {nameOf(item.entity_id)}</span>
          </span>
          <strong className="whitespace-nowrap font-semibold">
            {item.direction === "inflow" ? "+" : "-"}
            {amount(item.amount)}
          </strong>
        </li>
      ))}
    </ul>
  );
}
