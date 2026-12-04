import { useEffect, useState, useSyncExternalStore } from "react"

import { cn } from "@/lib/utils"
import loopSrc from "/assets/images/dawnai-logo-loop.svg"
import revealSrc from "/assets/images/dawnai-logo-reveal.svg"

const PLAYED_KEY = "dawnai-brand-reveal-played"
// reveal 动画的最后一个元素约在 1.5 秒结束，留一点余量再切换
const REVEAL_MS = 1600
// 与 AuthLayout 左栏的 lg:flex 断点一致（Tailwind 的 lg 是 1024px）
const LARGE_SCREEN_QUERY = "(min-width: 1024px)"
const EDGE_MASK =
  "linear-gradient(to bottom, transparent 0%, #000 12%, #000 88%, transparent 100%)"

type Phase = "reveal" | "loop"

function subscribeLargeScreen(onChange: () => void) {
  const query = window.matchMedia(LARGE_SCREEN_QUERY)
  query.addEventListener("change", onChange)
  return () => query.removeEventListener("change", onChange)
}

function getLargeScreen() {
  return window.matchMedia(LARGE_SCREEN_QUERY).matches
}

function shouldPlayReveal(): boolean {
  try {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return false
    }
    return window.sessionStorage.getItem(PLAYED_KEY) === null
  } catch {
    return true
  }
}

function markRevealPlayed() {
  try {
    window.sessionStorage.setItem(PLAYED_KEY, "1")
  } catch {
    // 存储不可用时每次打开都会播放 reveal，不影响功能
  }
}

function BrandAnimationStage() {
  const [playReveal] = useState(shouldPlayReveal)
  const [phase, setPhase] = useState<Phase>(playReveal ? "reveal" : "loop")
  const [revealLoaded, setRevealLoaded] = useState(false)

  useEffect(() => {
    if (!playReveal) return
    markRevealPlayed()
    // 预加载 loop：reveal 播完后再挂载它，让它从第 0 帧开始，
    // 与 reveal 的末帧对齐，淡入时不会错位
    new Image().src = loopSrc
  }, [playReveal])

  useEffect(() => {
    const timer =
      playReveal && revealLoaded
        ? window.setTimeout(() => setPhase("loop"), REVEAL_MS)
        : undefined
    return () => window.clearTimeout(timer)
  }, [playReveal, revealLoaded])

  return (
    <div
      role="img"
      aria-label="dawnAI"
      data-testid="brand-animation"
      data-phase={phase}
      className="relative aspect-[2/1] w-full"
      style={{ maskImage: EDGE_MASK, WebkitMaskImage: EDGE_MASK }}
    >
      {phase === "loop" && (
        <img
          src={loopSrc}
          alt=""
          aria-hidden="true"
          draggable={false}
          className="absolute inset-0 size-full"
        />
      )}
      {playReveal && (
        <img
          src={revealSrc}
          alt=""
          aria-hidden="true"
          draggable={false}
          onLoad={() => setRevealLoaded(true)}
          onError={() => setPhase("loop")}
          className={cn(
            "pointer-events-none absolute inset-0 size-full transition-opacity duration-300",
            phase === "loop" ? "opacity-0" : "opacity-100",
          )}
        />
      )}
    </div>
  )
}

// 左栏在小于 lg 的屏幕上只是被 CSS 隐藏，这里不挂载，
// 避免白白加载 SVG，也避免提前消耗「首次播放」的机会。
export function BrandAnimation() {
  const isLargeScreen = useSyncExternalStore(
    subscribeLargeScreen,
    getLargeScreen,
    () => false,
  )
  return isLargeScreen ? <BrandAnimationStage /> : null
}
