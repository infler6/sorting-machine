// Bundle the static site as a single file that can be opened without a web server.
import {readFile, writeFile} from "node:fs/promises";
import {extname} from "node:path";

const path = file => new URL("../" + file, import.meta.url);
const read = file => readFile(path(file), "utf8");
const styles = ["styles.css", "scene.css"];
const scripts = ["assets/three.min.js", "textures.js", "audio.js", "scene.js", "story.js"];
const notices = ["assets/THREE-LICENSE.txt", "assets/fonts/BodoniModa-OFL.txt", "assets/fonts/DMSans-OFL.txt"];
const mime = { ".jpg": "image/jpeg", ".woff2": "font/woff2" };
let html = await read("index.html");

const scriptTag = /<script\s+src=["']([^"']+)["']\s*>\s*<\/script>/gi;
const order = [...html.matchAll(scriptTag)].map(match => match[1]);
if (order.join("|") !== scripts.join("|")) {
  throw new Error("Expected these scripts in order: " + scripts.join(", "));
}
for (const file of styles) {
  const tag = '<link rel="stylesheet" href="'+file+'">';
  if (!html.includes(tag)) throw new Error("Missing stylesheet " + file);
  const css = await read(file);
  html = html.replace(tag, () => "<style>\n" + css + "\n</style>");
}

// Discover local image and font references from HTML and CSS, including fallback art.
const files = new Set(html.match(/\bassets\/(?:fonts\/)?[\w.-]+\.(?:jpg|woff2)\b/g));
for (const file of files) {
  const src = (await readFile(path(file))).toString("base64");
  html = html.replaceAll(file, "data:"+mime[extname(file)]+";base64,"+src);
}

// Validate markup and CSS before inserting JavaScript. Three.js contains assignments
// to src and href that are not resource declarations in this document.
const markup = html.replace(scriptTag, "");
const refs = /(?:\b(?:src|href|poster|srcset)\s*=\s*|url\(\s*|@import\s+)["']?([^"'\s)]+)/gi;
for (const [, ref] of markup.matchAll(refs)) {
  if (!/^(?:data:|#)/i.test(ref)) throw new Error("Unbundled reference " + ref);
}

const inline = text => text.replace(/<\/script/gi, "<\\/script");
const code = await Promise.all(scripts.map(read));
html = html.replace(scriptTag, (_, file) => "<script>\n" + inline(code[scripts.indexOf(file)]) + "\n</script>");
const licenses = await Promise.all(notices.map(read));
html = html.replace("</body>", () =>
  '<script type="text/plain" id="third-party-licenses">\n'+inline(licenses.join("\n\n"))+'\n</script>\n</body>');
await writeFile(path("Sorting-Machine.html"),html);
console.log("Built Sorting-Machine.html (" + Buffer.byteLength(html) + " bytes)");
