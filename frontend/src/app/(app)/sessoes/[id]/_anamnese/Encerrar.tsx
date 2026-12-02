"use client";

import { useRef } from "react";
import { ArrowRight } from "lucide-react";
import { estiloBotao } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { useAvancar, type Mensagem } from "./AnamneseChat";

const TEXTOS = {
  anamnese: {
    botao: "Montar o plano",
    titulo: "Encerrar a anamnese?",
    // sem "ao/a" + nome: a api nao diz o genero do paciente
    texto: "Você não vai poder fazer novas perguntas ao paciente até o retorno. A conversa e as anotações continuam no painel ao lado.",
    confirmar: "Encerrar e montar o plano",
  },
  retorno: {
    botao: "Ver o feedback",
    titulo: "Encerrar o retorno?",
    texto: "A consulta termina aqui e a conversa é avaliada pela rubrica. Depois disso, você não pode mais fazer perguntas ao paciente.",
    confirmar: "Encerrar e ver o feedback",
  },
};

export function Encerrar({ sessaoId, etapa, disabled }: { sessaoId: string; etapa: Mensagem["etapa"]; disabled: boolean }) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const { mutate, isPending, error } = useAvancar(sessaoId, `${etapa}/encerrar`);
  const t = TEXTOS[etapa];
  const encerrar = () => mutate(undefined, { onSuccess: () => dialogo.current?.close() });
  // a avaliacao do retorno leva alguns segundos
  const avaliando = isPending && etapa === "retorno";

  return (
    <>
      <button type="button" className={estiloBotao("primary", true)} disabled={disabled} onClick={() => dialogo.current?.showModal()}>
        {t.botao}
        <ArrowRight size={16} strokeWidth={1.5} aria-hidden className="hidden md:block" />
      </button>

      <dialog
        ref={dialogo}
        aria-labelledby="encerrar-titulo"
        aria-describedby="encerrar-texto"
        className="m-auto w-[calc(100%-32px)] max-w-[440px] p-6 border border-line rounded-lg bg-surface text-fg shadow-[var(--overlay)] backdrop:bg-black/60"
      >
        <div className="flex flex-col gap-3">
          <h2 id="encerrar-titulo" className="m-0 text-[18px] leading-[26px] font-semibold tracking-[-0.02em]">{t.titulo}</h2>
          <p id="encerrar-texto" className="m-0 text-fg-muted">{t.texto}</p>
          {error && error.codigo !== "etapa_invalida" && <Alert type="danger" onTentar={encerrar}>{error.mensagem}</Alert>}
          {/* montado sempre: o leitor de tela so anuncia mudanca em regiao que ja existe */}
          <p role="status" className="sr-only">{avaliando && "Avaliando a consulta. Isso leva alguns segundos."}</p>
          <div className="flex flex-wrap justify-end gap-2 pt-3">
            <button type="button" className={estiloBotao("secondary", true)} onClick={() => dialogo.current?.close()}>
              Continuar conversando
            </button>
            <button type="button" className={estiloBotao("primary", true)} disabled={isPending} onClick={encerrar}>
              {avaliando ? "Avaliando a consulta…" : t.confirmar}
            </button>
          </div>
        </div>
      </dialog>
    </>
  );
}
