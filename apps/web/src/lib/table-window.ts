/** Which rows or columns of a large table are worth putting on the page. */

export type Window = { start: number; end: number; before: number; after: number };

export function visibleWindow(
  sizes: number[],
  scroll: number,
  viewport: number,
  overscan: number,
): Window {
  let start = 0;
  let before = 0;
  while (start < sizes.length && before + sizes[start] <= scroll) before += sizes[start++];
  let end = start;
  let reach = before;
  while (end < sizes.length && reach < scroll + viewport) reach += sizes[end++];

  for (let i = 0; i < overscan && start > 0; i++) before -= sizes[--start];
  end = Math.min(sizes.length, end + overscan);
  const after = sizes.slice(end).reduce((sum, size) => sum + size, 0);
  return { start, end, before, after };
}
