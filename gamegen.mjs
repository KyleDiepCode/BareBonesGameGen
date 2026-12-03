// Sends your prompt -- and only your prompt -- to BayLeaf via LangChain and saves the HTML.
// No system prompt, no instructions, no sampling params. One user message: your text.
//
// Usage: node gamegen.mjs "your prompt"    (or run with no args to type it in)
// Env:   BAYLEAF_API_KEY (sk-bayleaf-... ; defaults to "campus" for UCSC Campus Pass)
//        BAYLEAF_MODEL   (default openrouter:deepseek/deepseek-v4.1-flash-1017)
import { ChatPromptTemplate } from "@langchain/core/prompts";
import { ChatOpenAI } from "@langchain/openai";
import { NOTES_MARKER } from "./designNotes.js";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createInterface } from "node:readline/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

function loadEnvFile() {
  let text;
  try {
    text = readFileSync(new URL(".env", import.meta.url), "utf8");
  } catch (error) {
    if (error.code === "ENOENT") return;
    throw error;
  }
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$/);
    if (!match || process.env[match[1]] !== undefined) continue;
    let value = match[2];
    if (/^(['"]).*\1$/.test(value)) value = value.slice(1, -1);
    else value = value.replace(/\s+#.*$/, "").trim();
    if (value) process.env[match[1]] = value;
  }
}

loadEnvFile();

const MODEL = process.env.BAYLEAF_MODEL ?? "openrouter:deepseek/deepseek-v4.1-flash-1017";
const OUT_DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "games");

async function getPrompt() {
  if (process.argv.length > 2) return process.argv.slice(2).join(" ");
  const rl = createInterface({ input: process.stdin, output: process.stderr });
  const p = await rl.question("Prompt: ");
  rl.close();
  return p;
}

const prompt = (await getPrompt()).trim();
if (!prompt) { console.error("No prompt given."); process.exit(1); }

const model = new ChatOpenAI({
  model: MODEL,
  apiKey: process.env.BAYLEAF_API_KEY ?? "campus",
  configuration: {
    baseURL: "https://api.bayleaf.dev/v1",
    defaultHeaders: { "User-Agent": "game-gen/1.0" }, // Cloudflare blocks some default UAs
  },
});

// A single user message whose content is exactly your prompt.
// Passed as a variable, so any { } in your prompt are kept as literal text.
const template = ChatPromptTemplate.fromMessages([["user", "{prompt}"]]);

console.error(`Sending to ${MODEL}...`);
const res = await template.pipe(model).invoke({ prompt });
const reply = typeof res.content === "string"
  ? res.content
  : res.content.map(c => c.text ?? "").join("");

// Output-side only: pull the largest code block if the reply wraps HTML in ``` fences.
const blocks = [...reply.matchAll(/```(?:html)?[^\n]*\n([\s\S]*?)```/gi)]
  .map(m => m[1]).filter(b => b.includes("<"));
const html = blocks.length ? blocks.reduce((a, b) => (b.length > a.length ? b : a)) : reply;

mkdirSync(OUT_DIR, { recursive: true });
const d = new Date(), z = n => String(n).padStart(2, "0");
const stamp = `${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}${z(d.getSeconds())}`;
const htmlPath = path.join(OUT_DIR, `game-${stamp}.html`);
writeFileSync(htmlPath, `${NOTES_MARKER}\n${html}`);
writeFileSync(path.join(OUT_DIR, `game-${stamp}.raw.txt`),
  `PROMPT:\n${prompt}\n\nMODEL: ${MODEL}\n\nREPLY:\n${reply}`);
console.log(htmlPath);
