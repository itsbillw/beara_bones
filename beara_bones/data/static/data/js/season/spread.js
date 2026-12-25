/* Where to write the race chart's names, given the heights of their lines (from the top down).

Names of teams that are close move apart by `gap`, sharing the shift, so that each stays as near its
line as it can. A crowd never moves a name that has room. All stay between `top` and `bottom`. */
/** @param {number[]} ys @param {number} gap @param {number} top @param {number} bottom */
export function spread(ys, gap, top, bottom) {
  if (!ys.length) return [];
  const step = Math.min(gap, (bottom - top) / Math.max(ys.length - 1, 1));
  // Without the gaps, names may share a height but not change order. A group that would is
  // placed at its average, which moves its names the least.
  const groups = [];
  ys.forEach((y, i) => {
    let group = { sum: y - i * step, count: 1 };
    while (groups.length) {
      const above = groups[groups.length - 1];
      if (above.sum / above.count <= group.sum / group.count) break;
      group = { sum: above.sum + group.sum, count: above.count + group.count };
      groups.pop();
    }
    groups.push(group);
  });
  const last = bottom - (ys.length - 1) * step;
  return groups
    .flatMap((g) => Array(g.count).fill(g.sum / g.count))
    .map((y, i) => Math.min(Math.max(y, top), last) + i * step);
}
