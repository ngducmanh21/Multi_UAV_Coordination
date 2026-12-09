export const campusReplays = [
  { key: "", title: "Campus · Heuristic", file: "./data/campus-example.json" },
  { key: "campus-gnn-mappo-v2", title: "Campus · Graph-MAPPO v2", file: "./data/campus-stable-example.json" },
  { key: "campus-gnn-mappo", title: "Campus · Graph-MAPPO v1", file: "./data/campus-learned-example.json" },
];

export const campusReplayFor = query =>
  campusReplays.find(({key}) => key === query.get("policy")) ?? campusReplays[0];

export function campusPage(page, {policy = "", view, live = false, archive = false} = {}) {
  const query = new URLSearchParams();
  if (policy) query.set("policy", policy);
  if (view) query.set("view", view);
  if (live) query.set("live", "1");
  if (archive) query.set("archive", "1");
  return query.size ? `${page}?${query}` : page;
}
