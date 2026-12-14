/**
 * The component's name, rendered beside its heading so a reader can refer to any part of the
 * page by name (ADR 0021). Every panel, table and card shows one.
 */
export function El({ name }: { name: string }) {
  return (
    <span className="el" data-el={name}>
      {name}
    </span>
  );
}
