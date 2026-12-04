import { Link } from "@tanstack/react-router"

import { useTheme } from "@/components/theme-provider"
import { cn } from "@/lib/utils"
import logoCobalt from "/assets/images/dawnai-logo-cobalt.svg"
import logoWhite from "/assets/images/dawnai-logo-white.svg"
import iconCobalt from "/assets/images/dawnai-symbol-cobalt.svg"
import iconWhite from "/assets/images/dawnai-symbol-white.svg"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  asLink = true,
}: LogoProps) {
  const { resolvedTheme } = useTheme()
  const isDark = resolvedTheme === "dark"

  const fullLogo = isDark ? logoWhite : logoCobalt
  const iconLogo = isDark ? iconWhite : iconCobalt

  const content =
    variant === "responsive" ? (
      <>
        <img
          src={fullLogo}
          alt="dawnAI"
          className={cn(
            "h-8 w-auto group-data-[collapsible=icon]:hidden",
            className,
          )}
        />
        <img
          src={iconLogo}
          alt="dawnAI"
          className={cn(
            "size-6 hidden group-data-[collapsible=icon]:block",
            className,
          )}
        />
      </>
    ) : (
      <img
        src={variant === "full" ? fullLogo : iconLogo}
        alt="dawnAI"
        className={cn(variant === "full" ? "h-8 w-auto" : "size-6", className)}
      />
    )

  if (!asLink) {
    return content
  }

  return <Link to="/">{content}</Link>
}
