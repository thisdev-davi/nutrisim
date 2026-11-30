"use client";

import { useAuth } from "@/components/providers/AuthProvider";
import { Button } from "@/components/ui/Button";
import { LogOut } from "lucide-react";

export function LogoutButton() {
  const { logout } = useAuth();
  return (
    // "!" vence o hover neutro da variante
    <Button type="button" variant="ghost" className="hover:text-danger! hover:bg-danger-soft!" onClick={logout} title="Sair da conta">
      <LogOut size={16} strokeWidth={1.5} aria-hidden />
      Sair
    </Button>
  );
}
