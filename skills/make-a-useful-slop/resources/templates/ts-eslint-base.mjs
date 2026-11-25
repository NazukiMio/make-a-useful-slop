import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-floating-promises": "error",
      "no-empty": "error",
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            // [FORGER_INJECTION_SLOT: ARCHITECTURE_BOUNDARIES]
          ],
        },
      ],
    },
  },
);
