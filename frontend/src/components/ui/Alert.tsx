import { ReactNode } from "react";
import { Check, CircleAlert, TriangleAlert } from "lucide-react";

interface AlertProps {
  type?: "danger" | "warning" | "success";
  title?: string;
  children: ReactNode;
  action?: ReactNode;
  // mostra o "Tentar de novo" padrao no lugar de action
  onTentar?: () => void;
}

const styles = {
  danger: { box: "border-transparent bg-danger-soft text-danger", Icon: CircleAlert },
  warning: { box: "border-transparent bg-warning-soft text-warning", Icon: TriangleAlert },
  success: { box: "border-transparent bg-success-soft text-success", Icon: Check },
};

export function Alert({ type = "danger", title, children, action, onTentar }: AlertProps) {
  const acao = onTentar ? <button type="button" onClick={onTentar} className="text-[13px] font-medium underline cursor-pointer">Tentar de novo</button> : action;
  const { box, Icon } = styles[type];

  return (
    <div role={type === "danger" ? "alert" : undefined} className={`flex gap-2 border px-4 py-3 rounded-md text-[13px] leading-5 ${box}`}>
      <Icon size={16} strokeWidth={1.5} aria-hidden className="shrink-0 mt-0.5" />
      <div className="flex flex-col gap-1 min-w-0">
        {title && <p className="font-semibold text-[14px] leading-5">{title}</p>}
        <div>{children}</div>
        {acao && <div>{acao}</div>}
      </div>
    </div>
  );
}
