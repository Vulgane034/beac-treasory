import { useId } from "react";
import { useGroup } from "../features/group";
import { useSession } from "../features/session";

/** `withGroup` : la page sait additionner toutes les banques. */
export function ScopeSelect({ withGroup }: { withGroup: boolean }) {
  const id = useId();
  const { group, bank, scope } = useGroup();
  const { setEntity } = useSession();
  const value = withGroup ? (scope?.entity.entity_id ?? "") : bank.entity.entity_id;
  return (
    <span className="flex items-center gap-2">
      <label htmlFor={id} className="text-muted">
        Périmètre
      </label>
      <select
        id={id}
        className="field w-auto cursor-pointer pr-8 font-semibold"
        value={value}
        onChange={(event) => setEntity(event.target.value || null)}
      >
        {withGroup ? <option value="">Tout le groupe</option> : null}
        {group.entities.map(({ entity }) => (
          <option key={entity.entity_id} value={entity.entity_id}>
            {entity.entity_name}, {entity.country}
          </option>
        ))}
      </select>
    </span>
  );
}
