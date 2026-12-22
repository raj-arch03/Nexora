import * as React from "react";
import { cn } from "@/lib/utils";

type ButtonVariant = "primary" | "secondary" | "outline" | "ghost";
type ButtonSize = "sm" | "md";

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    "bg-brand-600 text-white hover:bg-brand-700 border-transparent shadow-sm focus-visible:ring-brand-500",
  secondary:
    "bg-slate-100 text-[#17243B] hover:bg-slate-200 border-transparent dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700 focus-visible:ring-slate-400",
  outline:
    "bg-white text-[#17243B] border-[#E2E8F0] hover:bg-[#F4F6FA] dark:bg-[#111A2E] dark:text-slate-200 dark:border-slate-700 dark:hover:bg-slate-800 focus-visible:ring-brand-500",
  ghost:
    "bg-transparent text-slate-600 border-transparent hover:bg-slate-100 hover:text-[#17243B] dark:text-slate-300 dark:hover:bg-slate-800 focus-visible:ring-brand-500",
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs",
  md: "h-9 px-4 text-sm",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "outline", size = "sm", type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-xl border font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 dark:focus-visible:ring-offset-[#0B1120]",
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    />
  )
);

Button.displayName = "Button";
