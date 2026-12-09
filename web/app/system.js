const query = new URLSearchParams(location.search);
if (query.get("archive") === "1" || query.has("policy")) {
  await import("./systemReplay.js");
} else {
  await import("./liveSystem.js");
}
