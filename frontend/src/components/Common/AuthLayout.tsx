import { Appearance } from "@/components/Common/Appearance"
import { BrandAnimation } from "@/components/Common/BrandAnimation"
import { LanguageSwitcher } from "@/components/Common/LanguageSwitcher"
import { Logo } from "@/components/Common/Logo"
import { Footer } from "./Footer"

interface AuthLayoutProps {
  children: React.ReactNode
}

// 渐变坐标和缩放方式与动画 SVG 完全一致，并向四周延伸，
// 这样动画画布的边缘与左栏背景连成一体，不会出现接缝。
function BrandBackdrop() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 1200 600"
      preserveAspectRatio="xMidYMid meet"
      className="absolute inset-0 size-full"
    >
      <defs>
        <linearGradient
          id="dawnai-auth-backdrop"
          x1="0"
          y1="0"
          x2="1200"
          y2="600"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0" stopColor="#1034FF" />
          <stop offset=".55" stopColor="#0B2BD9" />
          <stop offset="1" stopColor="#071A8C" />
        </linearGradient>
      </defs>
      <rect
        x="-6000"
        y="-6000"
        width="13200"
        height="12600"
        fill="url(#dawnai-auth-backdrop)"
      />
    </svg>
  )
}

export function AuthLayout({ children }: AuthLayoutProps) {
  return (
    <div className="grid min-h-svh lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-[#0B2BD9] lg:flex lg:items-center lg:justify-center">
        <BrandBackdrop />
        <BrandAnimation />
      </div>
      <div className="flex flex-col gap-4 p-6 md:p-10">
        <div className="flex justify-end gap-2">
          <LanguageSwitcher />
          <Appearance />
        </div>
        <div className="flex flex-1 items-center justify-center">
          <div className="w-full max-w-xs">
            <div className="mb-6 flex justify-center lg:hidden">
              <Logo variant="icon" className="size-12" asLink={false} />
            </div>
            {children}
          </div>
        </div>
        <Footer />
      </div>
    </div>
  )
}
