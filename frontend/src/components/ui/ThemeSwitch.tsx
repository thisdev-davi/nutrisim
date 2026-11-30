"use client"

import { useTheme } from "next-themes"
import { Moon, Sun } from "lucide-react";

// o icone troca pela classe do next-themes, como na Logo: nada espera montar
const ThemeSwitch = ({ className = "" }: { className?: string }) => {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <button type="button" aria-label="Trocar tema" title="Trocar tema" className={className} onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
      <Moon size={16} strokeWidth={1.5} aria-hidden className="[.light_&]:hidden" />
      <Sun size={16} strokeWidth={1.5} aria-hidden className="hidden [.light_&]:block" />
    </button>
  );
};

export default ThemeSwitch;
