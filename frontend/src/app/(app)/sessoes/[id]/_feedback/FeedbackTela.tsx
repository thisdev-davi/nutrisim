"use client";

import { useQuery } from "@tanstack/react-query";
import { Sparkle } from "lucide-react";
import { api, type Erro } from "@/lib/api";
import { Alert } from "@/components/ui/Alert";
import { Etapas } from "@/components/ui/Etapas";
import { Fala, hora, useSessao } from "../_anamnese/AnamneseChat";

interface Informacao {
  informacao: string;
  trecho: string | null;
}

export interface Avaliacao {
  nota: number;
  descobertas_pct: number | null;
  conduta_esperada: "plano" | "encaminhamento";
  conduta_escolhida: "plano" | "encaminhamento";
  criterios: { criterio: number; nome: string; peso: number; nivel: "insuficiente" | "parcial" | "adequado" | "excelente"; pontos: number; justificativa: string }[];
  pontos_fortes: string[];
  lacunas: string[];
  descobertas: Informacao[];
  nao_descobertas: Informacao[];
}

const CONDUTA = { plano: "Montar o plano alimentar", encaminhamento: "Encaminhar o paciente" };

const SECOES = [
  ["resumo", "Resumo"],
  ["criterios", "Nota por critério"],
  ["pontos-fortes", "Pontos fortes"],
  ["lacunas", "Lacunas"],
  ["informacoes", "Informações da ficha"],
  ["conversa", "Conversa completa"],
] as const;

const num = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
const SECAO = "flex flex-col gap-3 p-5 border border-line rounded-lg scroll-mt-4";
const TITULO = "m-0 text-[15px] leading-[22px] font-semibold";
const SUBTITULO = "m-0 text-[14px] leading-5 font-medium";
const VAZIO = "m-0 text-[13px] leading-5 text-fg-muted";

function Lista({ itens, vazio }: { itens: string[]; vazio: string }) {
  if (!itens.length) return <p className={VAZIO}>{vazio}</p>;
  return <ul className="m-0 pl-5 flex flex-col gap-2">{itens.map((t, i) => <li key={i}>{t}</li>)}</ul>;
}

export function FeedbackTela({ sessaoId }: { sessaoId: string }) {
  const { data: sessao } = useSessao(sessaoId);
  // o encerrar do retorno ja deixa a avaliacao no cache; o get so reabre a sessao concluida
  const { data: a, error, refetch } = useQuery({
    queryKey: ["feedback", sessaoId],
    queryFn: () => api<Avaliacao>(`/sessoes/${sessaoId}/feedback`),
    retry: false,
    staleTime: Infinity,
  });
  const nome = sessao?.paciente.nome ?? "";

  return (
    <div className="flex-1 min-h-0 flex flex-col">
      <Etapas atual={5} compacta />
      <div className="px-4 py-2 md:px-8 md:py-4 border-b border-line">
        <Etapas atual={5} />
      </div>
      {/* focavel: sem link dentro, so assim o teclado rola a area (axe scrollable-region-focusable) */}
      <div tabIndex={0} role="region" aria-label="Feedback da consulta" className="flex-1 min-h-0 overflow-y-auto px-4 py-4 md:px-6 md:py-8 focus-visible:outline-offset-[-2px]">
        <div className="w-full max-w-[960px] mx-auto flex gap-10">
          <div className="flex-1 min-w-0 max-w-[720px] mx-auto flex flex-col gap-6">
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="m-0 text-[18px] leading-[26px] font-semibold">Feedback da consulta</h1>
              <span className="inline-flex items-center gap-[6px] h-6 px-[10px] rounded-full bg-accent-soft text-accent text-[12px] font-medium leading-none whitespace-nowrap">
                <Sparkle size={12} strokeWidth={1.5} aria-hidden />
                Gerado por IA
              </span>
            </div>

            {error ? (
              <Alert type="danger" onTentar={() => refetch()}>
                {(error as unknown as Erro).mensagem ?? "Não foi possível carregar o feedback."}
              </Alert>
            ) : !a ? (
              <div aria-busy="true" aria-label="Carregando o feedback" className="flex flex-col gap-4">
                <div className="h-[120px] rounded-lg bg-surface-raised" />
                <div className="h-[240px] rounded-lg bg-surface-raised" />
              </div>
            ) : (
              <>
                <section id="resumo" className={SECAO}>
                  <h2 className="sr-only">Resumo</h2>
                  <p className="m-0 flex items-baseline gap-2">
                    <span className="font-mono text-[32px] leading-10 font-medium">{num(a.nota)}</span>
                    <span className="text-fg-muted">de 100 pontos</span>
                  </p>
                  <dl className="m-0 grid grid-cols-1 sm:grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[14px] leading-5">
                    {a.descobertas_pct !== null && (
                      <>
                        <dt className="text-fg-muted">Informações descobertas</dt>
                        <dd className="m-0 mb-2 sm:mb-0 font-mono">{num(a.descobertas_pct)}%</dd>
                      </>
                    )}
                    <dt className="text-fg-muted">Sua conduta</dt>
                    <dd className="m-0 mb-2 sm:mb-0">{CONDUTA[a.conduta_escolhida]}</dd>
                    <dt className="text-fg-muted">Conduta esperada</dt>
                    <dd className="m-0">{CONDUTA[a.conduta_esperada]}</dd>
                  </dl>
                </section>

                <section id="criterios" className={SECAO}>
                  <h2 className={TITULO}>Nota por critério</h2>
                  <ul className="m-0 p-0 list-none flex flex-col">
                    {a.criterios.map((c) => (
                      <li key={c.criterio} className="flex flex-col gap-1 py-3 border-t border-line first:border-0 first:pt-0 last:pb-0">
                        <h3 className={`${SUBTITULO} flex flex-wrap justify-between gap-x-3`}>
                          {c.nome}
                          <span className="font-mono text-fg-muted">{num(c.pontos)} de {num(c.peso)}</span>
                        </h3>
                        <span className="text-[13px] leading-5 text-fg-muted">Nível {c.nivel}</span>
                        <p className="m-0 text-[14px] leading-[22px]">{c.justificativa}</p>
                      </li>
                    ))}
                  </ul>
                </section>

                <section id="pontos-fortes" className={SECAO}>
                  <h2 className={TITULO}>Pontos fortes</h2>
                  <Lista itens={a.pontos_fortes} vazio="Nenhum ponto forte destacado." />
                </section>

                <section id="lacunas" className={SECAO}>
                  <h2 className={TITULO}>Lacunas</h2>
                  <Lista itens={a.lacunas} vazio="Nenhuma lacuna apontada." />
                </section>

                <section id="informacoes" className={SECAO}>
                  <h2 className={TITULO}>Informações da ficha</h2>
                  {a.descobertas_pct === null ? (
                    <p className={VAZIO}>Este caso não tinha informações ocultas.</p>
                  ) : (
                    <>
                      <h3 className={SUBTITULO}>Não descobertas ({a.nao_descobertas.length})</h3>
                      <Lista itens={a.nao_descobertas.map((i) => i.informacao)} vazio="Você descobriu todas." />
                      <h3 className={SUBTITULO}>Descobertas ({a.descobertas.length})</h3>
                      {a.descobertas.length ? (
                        <ul className="m-0 pl-5 flex flex-col gap-2">
                          {a.descobertas.map((i) => (
                            <li key={i.informacao}>
                              {i.informacao}
                              {i.trecho && <q className="block text-[13px] leading-5 text-fg-muted">{i.trecho}</q>}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className={VAZIO}>Nenhuma informação oculta foi descoberta.</p>
                      )}
                    </>
                  )}
                </section>
              </>
            )}

            {/* a conversa vem da sessao, entao aparece mesmo se o feedback falhar */}
            <section id="conversa" className={SECAO}>
              <h2 className={TITULO}>Conversa completa</h2>
              {(["anamnese", "retorno"] as const).map((etapa) => (
                <div key={etapa} className="flex flex-col gap-4">
                  <h3 className={SUBTITULO}>{etapa === "anamnese" ? "Anamnese" : "Retorno"}</h3>
                  {sessao?.mensagens
                    .filter((m) => m.etapa === etapa)
                    .map((m) =>
                      m.autor === "paciente" ? (
                        <Fala key={m.id} nome={nome} meta={`${nome} · ${hora(m.criada_em)}`}>{m.texto}</Fala>
                      ) : (
                        <Fala key={m.id} meta={`Você · ${hora(m.criada_em)}`}>{m.texto}</Fala>
                      ),
                    )}
                </div>
              ))}
            </section>
          </div>

          {/* ponytail: sem marcar a secao atual na rolagem; os links ja levam a cada uma */}
          {a && (
          <nav aria-label="Nesta página" className="hidden xl:block sticky top-0 self-start w-[200px] shrink-0">
            <ol className="m-0 p-0 list-none border-l border-line">
              {SECOES.map(([id, rotulo]) => (
                <li key={id}>
                  <a href={`#${id}`} className="block px-3 py-1 text-[13px] leading-5 font-medium text-fg-muted hover:text-fg">{rotulo}</a>
                </li>
              ))}
            </ol>
          </nav>
          )}
        </div>
      </div>
    </div>
  );
}
