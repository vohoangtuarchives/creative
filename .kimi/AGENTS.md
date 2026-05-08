# Creative House — Agent Rules

> These rules govern all agent operations in this project. Violations must be reported to the user before proceeding.

## RULE 1: DB-First Architecture Only

- **Database (Gel/EdgeDB) is the sole source of truth.**
- Never create, modify, or rely on JSON files in `content/novels/` as a source of truth.
- Astro reads novels directly from Gel DB via the custom content loader (`website/src/content/loaders/novelLoader.ts`).
- If JSON files appear in `content/novels/`, delete them immediately and investigate why.
- The sync script `scripts/sync_db_to_content.py` has been removed. Do not recreate it.

## RULE 2: Always Report Before Major Changes

- Before modifying core code (pipeline, database schema, build system, master loop), state clearly what you are about to change and why.
- Wait for user acknowledgment before proceeding.
- "Major changes" include: refactoring pipelines, switching architectures, deleting files, modifying docker-compose, changing build scripts.

## RULE 3: Narrative Pipeline Is the Only Production Pipeline

- `narrative/pipeline.py` + `NarrativeDB` is the ONLY pipeline for writing novels.
- `orchestrator/novel_pipeline.py` exists for reference only. Do not run it in production.
- `scripts/run_novel.py`, `scripts/novel_continuous.py`, and similar scripts that import `NovelPipeline` must NOT be used to generate chapters.
- When the new pipeline has bugs, fix the new pipeline. Do not fall back to the old one.

## RULE 4: Astro Reads from DB, Not Files

- Astro SSG uses a custom content loader that queries Gel DB at build time.
- `website/package.json` must NOT run any sync script before `astro build`.
- The `novels` collection in `content.config.ts` uses `novelLoader()`, not `glob()`.
- Pages (`[slug].astro`, `[num].astro`) read from `getCollection('novels')`, not `fs.readFileSync`.
