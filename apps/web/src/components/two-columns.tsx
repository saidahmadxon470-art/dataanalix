import type { ReactNode } from "react";

export type Column = {
  key: string;
  /** About how tall it is, in lines of a list. */
  tall: number;
  node: ReactNode;
};

/**
 * Panes in two columns without holes between them: each goes to the column that is shorter so far.
 * On a phone there is one column, and `order` keeps them in their order. One pane alone takes the
 * whole width.
 */
export function TwoColumns({ items, fill = false }: { items: Column[]; fill?: boolean }) {
  if (items.length < 2) return items[0]?.node;
  const sides: (Column & { place: number })[][] = [[], []];
  const length = [0, 0];
  items.forEach((item, place) => {
    const at = length[1] < length[0] ? 1 : 0;
    sides[at].push({ ...item, place });
    length[at] += item.tall;
  });
  return (
    <div className="flex min-w-0 flex-col gap-4 sm:gap-5 lg:grid lg:grid-cols-2">
      {sides.map((side, at) => (
        <div key={at} className="contents min-w-0 lg:flex lg:flex-col lg:gap-5">
          {side.map(({ key, place, node }) => (
            <div key={key} style={{ order: place }} className={`flex min-w-0 ${fill ? "lg:grow" : ""}`}>
              {node}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
