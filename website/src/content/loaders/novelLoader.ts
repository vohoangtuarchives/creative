import { execSync } from "child_process";
import type { Loader } from "astro:content";

export function novelLoader(): Loader {
  return {
    name: "novel-loader",
    load: async ({ store, logger }) => {
      const baseDir = "/opt/creative-house";
      try {
        const result = execSync(
          "/opt/creative-house/orchestrator/venv/bin/python3 scripts/export_novels_for_astro.py",
          {
            cwd: baseDir,
            encoding: "utf-8",
            env: {
              ...process.env,
              PYTHONPATH: "/opt/creative-house/orchestrator:/opt/creative-house/narrative",
            },
            timeout: 30000,
          }
        );
        const data = JSON.parse(result);
        for (const novel of data.novels) {
          // Skip test novels
          if (novel.slug.startsWith("test-")) continue;

          // Store novel metadata (chapters included inside)
          store.set({
            id: novel.slug,
            data: novel,
          });
        }
        logger.info(`Loaded ${data.novels.length} novels from Gel DB`);
      } catch (e) {
        logger.error(`Failed to load novels from DB: ${e}`);
        throw e;
      }
    },
  };
}
