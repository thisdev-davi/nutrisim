/** @jest-environment node */
import { requisitar } from "../api";

beforeAll(() => {
  Object.defineProperty(globalThis, "document", { value: { cookie: "" } });
});

describe("requisitar", () => {
  it("vira sem_conexao quando o backend nao responde", async () => {
    global.fetch = jest.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(requisitar("/auth/eu")).rejects.toMatchObject({ codigo: "sem_conexao", mensagem: expect.stringContaining("servidor") });
  });

  it("repassa o cancelamento de quem chamou", async () => {
    const controle = new AbortController();
    controle.abort();
    const cancelado = new DOMException("abortado", "AbortError");
    global.fetch = jest.fn().mockRejectedValue(cancelado);
    await expect(requisitar("/auth/eu", { signal: controle.signal })).rejects.toBe(cancelado);
  });
});
