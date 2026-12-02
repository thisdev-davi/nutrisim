"use client";

import { AnamneseChat, useSessao, type Etapa } from "./_anamnese/AnamneseChat";
import { CenariosTela } from "./_cenarios/CenariosTela";
import { FeedbackTela } from "./_feedback/FeedbackTela";
import { PlanoAlimentar } from "./_plano/PlanoAlimentar";

export const NUMERO_ETAPA: Record<Etapa, number> = { anamnese: 2, plano: 3, cenarios: 4, retorno: 5, feedback: 5 };

// le a etapa salva e abre a tela dela; carregando e erro ficam com o chat
export function EtapaSessao({ sessaoId }: { sessaoId: string }) {
  const { data: sessao } = useSessao(sessaoId);
  if (!sessao || sessao.etapa === "anamnese") return <AnamneseChat sessaoId={sessaoId} />;
  if (sessao.etapa === "plano") return <PlanoAlimentar sessaoId={sessaoId} />;
  if (sessao.etapa === "cenarios") return <CenariosTela sessaoId={sessaoId} />;
  // o retorno chega pelos cenarios ou pelo encaminhamento (adr-006): a mesma tela vale para os dois
  if (sessao.etapa === "retorno") return <AnamneseChat sessaoId={sessaoId} etapa="retorno" />;
  return <FeedbackTela sessaoId={sessaoId} />;
}
