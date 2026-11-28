import { describe, expect, it } from "vitest";
import { promises as fs } from "node:fs";
import path from "node:path";

/**
 * Régression sécurité FileBrowser / GED.
 *
 * Vérifie l'absence des patterns interdits après la migration des opérations
 * fichiers vers le proxy backend EGS (/api/v1/documents/*):
 *  - aucun jeton filebrowser_* écrit en localStorage (vol XSS possible)
 *  - aucun credential en dur (gnambaAdmin2025)
 *  - aucune authentification directe navigateur → FileBrowser
 */
const SRC_ROOT = path.resolve(__dirname, "..");
const FORBIDDEN_LOCALSTORAGE_WRITE = /localStorage\.setItem\(["']filebrowser_/;
const FORBIDDEN_LOCALSTORAGE_READ = /localStorage\.getItem\(['\"](token|access_token)['\"]/;
const FORBIDDEN_CREDENTIAL = /gnambaAdmin2025/;
const FORBIDDEN_CONFIG_TOKEN = /CONFIG\.\w+\.accessToken/;
const FORBIDDEN_FB_LOGIN = /FileBrowser.*\/login|\/api\/login|filebrowser.*login/i;

async function collectSourceFiles(): Promise<string[]> {
  const files: string[] = [];
  const walk = (dir: string) => {
    const entries = fs.readdir(dir, { withFileTypes: true });
    // eslint-disable-next-line no-void
    void entries.then((ents) => {
      for (const ent of ents) {
        const full = path.join(dir, ent.name);
        if (ent.isDirectory()) walk(full);
        else if (ent.isFile() && /\.(ts|tsx|js|jsx)$/.test(ent.name)) files.push(full);
      }
    });
  };
  // eslint-disable-next-line no-void
  void walk(SRC_ROOT);
  return files;
}

async function readSources(): Promise<Record<string, string>> {
  const files = await collectSourceFiles();
  const contents: Record<string, string> = {};
  for (const file of files) {
    try {
      contents[file] = await fs.readFile(file, "utf8");
    } catch {
      // ignore unreadable files
    }
  }
  return contents;
}

describe("FileBrowser security regression", () => {
  it("ne contient aucune écriture localStorage d'un jeton filebrowser_*", async () => {
    const sources = await readSources();
    let found = false;
    let where = "";
    for (const [file, content] of Object.entries(sources)) {
      if (FORBIDDEN_LOCALSTORAGE_WRITE.test(content)) {
        found = true;
        where = file;
        break;
      }
    }
    expect(found).toBe(false);
    if (found) console.error("Écriture filebrowser_* localStorage trouvée dans:", where);
  });

  it("ne contient aucun credential en dur gnambaAdmin2025", async () => {
    const sources = await readSources();
    let found = false;
    let where = "";
    for (const [file, content] of Object.entries(sources)) {
      if (FORBIDDEN_CREDENTIAL.test(content)) {
        found = true;
        where = file;
        break;
      }
    }
    expect(found).toBe(false);
    if (found) console.error("Credential gnambaAdmin2025 trouvé dans:", where);
  });

  it("ne contient pas d'authentification directe navigateur → FileBrowser", async () => {
    const sources = await readSources();
    let found = false;
    let where = "";
    for (const [file, content] of Object.entries(sources)) {
      // On ignore le proxy backend (appelé côté serveur, autorisé) et les tests eux-mêmes.
      if (file.includes("backend/")) continue;
      if (FORBIDDEN_FB_LOGIN.test(content)) {
        found = true;
        where = file;
        break;
      }
    }
    expect(found).toBe(false);
    if (found) console.error("Auth directe FileBrowser trouvée dans:", where);
  });

  it("ne contient aucune lecture localStorage d'un jeton token/access_token", async () => {
    const sources = await readSources();
    let found = false;
    let where = "";
    for (const [file, content] of Object.entries(sources)) {
      if (FORBIDDEN_LOCALSTORAGE_READ.test(content)) {
        found = true;
        where = file;
        break;
      }
    }
    expect(found).toBe(false);
    if (found) console.error("Lecture localStorage token/access_token trouvée dans:", where);
  });

  it("ne contient aucun token d'API côté client via CONFIG.*.accessToken", async () => {
    const sources = await readSources();
    let found = false;
    let where = "";
    for (const [file, content] of Object.entries(sources)) {
      if (FORBIDDEN_CONFIG_TOKEN.test(content)) {
        found = true;
        where = file;
        break;
      }
    }
    expect(found).toBe(false);
    if (found) console.error("CONFIG.*.accessToken côté client trouvé dans:", where);
  });
});
