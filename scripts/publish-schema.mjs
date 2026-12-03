import {
  readFileSync,
  writeFileSync,
  mkdirSync,
  cpSync,
  readdirSync,
} from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve, dirname, join } from "node:path";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const esc = (s) =>
  s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const inline = (s) =>
  esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
function markdown(source) {
  const lines = source.trim().split(/\r?\n/);
  let html = "";
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (line.startsWith("```")) {
      const code = [];
      while (++i < lines.length && !lines[i].startsWith("```"))
        code.push(lines[i]);
      html += `<pre><code>${esc(code.join("\n"))}</code></pre>`;
    } else if (line.startsWith("|")) {
      const rows = [];
      do {
        rows.push(lines[i]);
        i++;
      } while (i < lines.length && lines[i].startsWith("|"));
      i--;
      const cells = (r) =>
        r
          .slice(1, -1)
          .split("|")
          .map((c) => inline(c.trim()));
      html +=
        '<div class="schema-table" tabindex="0" role="region" aria-label="Bảng mô tả dữ liệu, có thể cuộn ngang"><table><thead><tr>' +
        cells(rows[0])
          .map((c) => `<th scope="col">${c}</th>`)
          .join("") +
        "</tr></thead><tbody>" +
        rows
          .slice(2)
          .map(
            (r) =>
              "<tr>" +
              cells(r)
                .map((c) => `<td>${c}</td>`)
                .join("") +
              "</tr>",
          )
          .join("") +
        "</tbody></table></div>";
    } else if (line.startsWith("### "))
      html += `<h3>${inline(line.slice(4))}</h3>`;
    else if (line.startsWith("- ")) {
      html += "<ul>";
      do {
        html += `<li>${inline(lines[i].slice(2))}</li>`;
        i++;
      } while (i < lines.length && lines[i].startsWith("- "));
      i--;
      html += "</ul>";
    } else html += `<p>${inline(line)}</p>`;
  }
  return html;
}
const doc = readFileSync(join(root, "docs/data/SCHEMA_V2.md"), "utf8");
const sections = doc
  .split(/^## /m)
  .slice(1)
  .map((section, i) => {
    const end = section.indexOf("\n"),
      title = section.slice(0, end).trim();
    return `<details class="schema-section" id="section-${i + 1}" ${i === 0 ? "open" : ""}><summary>${esc(title)}</summary><div class="section-body">${markdown(section.slice(end))}</div></details>`;
  })
  .join("\n");
const assets = join(root, "web/schema-data");
mkdirSync(assets, { recursive: true });
cpSync(join(root, "schemas/v2"), join(assets, "v2"), { recursive: true });
cpSync(join(root, "docs/data/SCHEMA_V2.md"), join(assets, "SCHEMA_V2.md"));
cpSync(
  join(root, "scenarios/examples/small-campus-v2.json"),
  join(assets, "scenario-example.json"),
);
cpSync(
  join(root, "tests/fixtures/run-v2.json"),
  join(assets, "run-example.json"),
);
const downloads = readdirSync(join(assets, "v2"))
  .filter((n) => n.endsWith(".json"))
  .map(
    (n) =>
      `<a download href="schema-data/v2/${n}">${esc(n.replace(".schema.json", ""))} ↓</a>`,
  )
  .join("");
const template = readFileSync(
  join(root, "scripts/templates/schema.html"),
  "utf8",
);
writeFileSync(
  join(root, "web/schema.html"),
  template
    .replace("<!-- SCHEMA_SECTIONS -->", sections)
    .replace("<!-- SCHEMA_DOWNLOADS -->", downloads),
);
console.log(
  "Published schema reference from canonical documentation and contracts.",
);
