import { defineConfig, devices } from "@playwright/test";

// e2e (NS-060): sobe o backend com o llm falso e o front contra ele.
// precisa de DATABASE_URL com as migracoes e a TACO aplicadas
const API = "http://localhost:8010";
const FRONT = "http://localhost:3010";
const reusar = !process.env.CI;

export default defineConfig({
  testDir: "e2e",
  testMatch: "*.e2e.ts", // fora do padrao do jest, que pegaria *.spec.ts
  timeout: 90_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: FRONT, trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "celular", use: { ...devices["Pixel 5"], viewport: { width: 360, height: 780 } } },
  ],
  webServer: [
    {
      command: "uv run uvicorn app.main:app --port 8010",
      cwd: "../../backend",
      url: `${API}/health`,
      reuseExistingServer: reusar,
      env: {
        LLM_FALSO: "1",
        LLM_MODELO: "falso",
        FRONTEND_URL: FRONT,
        LIMITE_LLM_POR_MINUTO: "1000",
        JWT_SECRET: process.env.JWT_SECRET ?? "segredo-so-do-e2e-com-32-caracteres-ou-mais",
        DATABASE_URL: process.env.DATABASE_URL ?? "",
      },
    },
    {
      // build de producao no ci: o next dev compila cada rota no primeiro acesso
      command: process.env.CI ? "npm run build && npx next start -p 3010" : "npx next dev -p 3010",
      url: `${FRONT}/login`,
      timeout: 180_000,
      reuseExistingServer: reusar,
      env: { NEXT_PUBLIC_BACK_END_API: API },
    },
  ],
});
