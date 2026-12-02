"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, History, Plus } from "lucide-react";
import { api } from "@/lib/api";
import { Alert } from "@/components/ui/Alert";
import { estiloBotao } from "@/components/ui/Button";
import { ETAPAS } from "@/components/ui/Etapas";
import { DIFICULDADE, type Etapa, type Sessao } from "../sessoes/[id]/_anamnese/AnamneseChat";
import { NUMERO_ETAPA } from "../sessoes/[id]/EtapaSessao";

interface ItemHistorico {
  id: string;
  etapa: Etapa | "feedback";
  perfil: string;
  dificuldade: Sessao["dificuldade"];
  criada_em: string;
  concluida: boolean;
  nota: number | null;
  descobertas_pct: number | null;
}

interface PontoEvolucao {
  numero: number;
  sessao_id: string;
  criada_em: string;
  nota: number;
  descobertas_pct: number | null;
}

interface Historico {
  sessoes: ItemHistorico[];
  evolucao: PontoEvolucao[];
}

const TITULO_SECAO = "m-0 text-[13px] leading-5 font-medium text-fg-muted";

const data = (iso: string) => new Date(iso).toLocaleDateString("pt-BR", { day: "numeric", month: "short" }).replace(" de ", " ").replace(".", "");
const num = (n: number | null) => (n === null ? "–" : String(Math.round(n)));

// svg na mao, como em CenariosTela: nota e descobertas dividem a escala de 0 a 100
function GraficoEvolucao({ pontos }: { pontos: PontoEvolucao[] }) {
  const [L, T, W, H] = [36, 8, 312, 148]; // area do plot dentro do viewBox 320x180
  const n = pontos.length;
  const x = (i: number) => (n === 1 ? (L + W) / 2 : L + ((W - L) * i) / (n - 1));
  const y = (v: number) => H - ((H - T) * v) / 100;
  // pula rotulos do eixo x para nao encavalar com muitas sessoes
  const passo = Math.ceil(n / 10);
  const descobertas = pontos.flatMap((p, i) => (p.descobertas_pct === null ? [] : [{ i, v: p.descobertas_pct }]));

  return (
    <figure className="m-0 flex flex-col gap-2">
      <svg viewBox="0 0 320 180" aria-hidden className="w-full max-w-[560px] text-fg-muted text-[11px]">
        {[0, 50, 100].map((v) => (
          <g key={v}>
            <line x1={L} x2={W} y1={y(v)} y2={y(v)} stroke="var(--line)" />
            <text x={L - 4} y={y(v) + 4} textAnchor="end" fill="currentColor">{v}</text>
          </g>
        ))}
        {pontos.map((p, i) => i % passo === 0 && (
          <text key={p.numero} x={x(i)} y={H + 14} textAnchor="middle" fill="currentColor">{p.numero}</text>
        ))}
        <text x={(L + W) / 2} y={178} textAnchor="middle" fill="currentColor">sessão concluída</text>
        <polyline points={pontos.map((p, i) => `${x(i)},${y(p.nota)}`).join(" ")} fill="none" stroke="var(--accent)" strokeWidth={2} />
        {/* tracejado: a serie se distingue sem depender da cor */}
        <polyline points={descobertas.map((d) => `${x(d.i)},${y(d.v)}`).join(" ")} fill="none" stroke="var(--fg-secondary)" strokeWidth={2} strokeDasharray="5 4" />
        {/* marcadores: com uma sessao so a linha nao aparece */}
        {pontos.map((p, i) => <circle key={p.numero} cx={x(i)} cy={y(p.nota)} r={3} fill="var(--accent)" />)}
        {descobertas.map((d) => <circle key={d.i} cx={x(d.i)} cy={y(d.v)} r={3} fill="var(--bg)" stroke="var(--fg-secondary)" strokeWidth={1.5} />)}
      </svg>
      <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] leading-5 text-fg-muted">
        <span className="inline-flex items-center gap-2"><span aria-hidden className="w-4 h-0.5 bg-accent" />Nota</span>
        <span className="inline-flex items-center gap-2"><span aria-hidden className="w-4 border-t-2 border-dashed border-fg-secondary" />Informações descobertas (%)</span>
      </figcaption>
      <table className="sr-only">
        <caption>Evolução por sessão concluída, de 0 a 100</caption>
        <thead><tr><th>Sessão</th><th>Data</th><th>Nota</th><th>Informações descobertas (%)</th></tr></thead>
        <tbody>
          {pontos.map((p) => (
            <tr key={p.numero}>
              <td>{p.numero}</td>
              <td>{data(p.criada_em)}</td>
              <td>{num(p.nota)}</td>
              <td>{p.descobertas_pct === null ? "Caso sem informação oculta" : `${num(p.descobertas_pct)}%`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

export default function HistoricoPage() {
  const { data: historico, isPending, error, refetch } = useQuery({ queryKey: ["historico"], queryFn: () => api<Historico>("/historico") });
  const sessoes = historico?.sessoes ?? [];

  return (
    <div className="w-full max-w-[960px] mx-auto px-4 pt-6 pb-8 md:px-10 md:pt-10 md:pb-16 flex-1 flex flex-col gap-8 md:gap-10">
      <div className="flex flex-col gap-2">
        <h1 className="m-0 font-display font-medium text-[24px] leading-[30px] md:text-[28px] md:leading-[34px] tracking-[-0.02em]">Histórico</h1>
        <p className="m-0 max-w-[62ch] text-fg-muted">Suas sessões e a evolução da nota e das informações descobertas na anamnese.</p>
      </div>

      {isPending ? (
        <div aria-busy="true" aria-label="Carregando o histórico" className="h-[260px] rounded-lg bg-surface-raised" />
      ) : error ? (
        <Alert type="danger" onTentar={() => refetch()}>
          Não foi possível carregar seu histórico. Verifique a conexão.
        </Alert>
      ) : (
        <>
          {historico.evolucao.length ? (
            <section aria-labelledby="evolucao" className="flex flex-col gap-4">
              <h2 id="evolucao" className={TITULO_SECAO}>Evolução</h2>
              <div className="p-5 md:p-6 border border-line rounded-lg bg-surface">
                <GraficoEvolucao pontos={historico.evolucao} />
              </div>
            </section>
          ) : (
            <div className="relative isolate overflow-hidden min-h-[240px] grid place-items-center px-4 py-12 border border-line rounded-lg">
              <span className="pontos -z-10" aria-hidden />
              <div className="flex flex-col items-center gap-3 text-center">
                <History size={24} strokeWidth={1.5} aria-hidden className="text-fg-muted" />
                <h2 className="m-0 text-[18px] leading-[26px] font-semibold">Nenhuma sessão concluída ainda</h2>
                <p className="m-0 max-w-[40ch] text-fg-muted">Quando você concluir a primeira sessão, o feedback dela aparece aqui para você rever.</p>
                {!sessoes.length && (
                  <Link href="/caso/novo" className={`${estiloBotao("primary")} mt-2`}>
                    <Plus size={16} strokeWidth={1.5} aria-hidden />
                    Nova sessão
                  </Link>
                )}
              </div>
            </div>
          )}

          {sessoes.length > 0 && (
            <section aria-labelledby="sessoes" className="flex flex-col gap-4">
              <h2 id="sessoes" className={TITULO_SECAO}>{sessoes.length} {sessoes.length === 1 ? "sessão" : "sessões"}</h2>
              <ul className="m-0 p-0 list-none border border-line rounded-lg overflow-hidden divide-y divide-line">
                {sessoes.map((s) => {
                  const etapa = NUMERO_ETAPA[s.etapa as Etapa];
                  return (
                    <li key={s.id}>
                      {/* a tela da sessao abre o feedback quando ela ja foi concluida */}
                      <Link href={`/sessoes/${s.id}`} className="group flex flex-wrap items-center gap-x-4 gap-y-1 min-h-11 py-3 pl-5 pr-4 transition-colors hover:bg-surface-hover">
                        <span className="flex flex-[1_1_220px] flex-col min-w-0">
                          <span className="text-[14px] leading-5 font-medium">{s.perfil}</span>
                          <span className="text-fg-muted text-[13px] leading-5">
                            <span className="font-mono">{data(s.criada_em)}</span> · Dificuldade {DIFICULDADE[s.dificuldade]}
                          </span>
                        </span>
                        <span className="text-[13px] leading-5 text-fg-secondary">
                          {s.concluida ? (
                            <>
                              Nota <span className="font-mono">{num(s.nota)}</span>
                              {s.descobertas_pct !== null && <> · <span className="font-mono">{num(s.descobertas_pct)}%</span> descoberto</>}
                            </>
                          ) : (
                            `Etapa ${etapa} de ${ETAPAS.length} · ${ETAPAS[etapa - 1]}`
                          )}
                        </span>
                        <span className="ml-auto inline-flex items-center gap-1 text-fg-muted text-[13px] leading-5 font-medium whitespace-nowrap group-hover:text-fg">
                          {s.concluida ? "Ver feedback" : "Continuar"}
                          <ChevronRight size={16} strokeWidth={1.5} aria-hidden />
                        </span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </section>
          )}
        </>
      )}
    </div>
  );
}
