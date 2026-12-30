import { useEffect, useRef } from 'react'

type Mode = 'chat' | 'audio' | 'call'
let previous: { mode: Mode; at: number } | undefined

// A family of phase-shifted curves. The resting shape is decorative, not a level meter.
export function Signal({ mode = 'chat' }: {mode?: Mode}) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current!
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    let frame = 0, target = .5, pointer = .5, strength = 0, hover = false
    const start = performance.now()
    const from = previous && previous.mode !== mode && start - previous.at < 450
      ? previous.mode : undefined
    const draw = (now: number) => {
      frame = 0
      const w = canvas.clientWidth, h = canvas.clientHeight
      if (!w || !h) return
      const d = Math.min(2, window.devicePixelRatio || 1)
      if (canvas.width !== Math.round(w*d) || canvas.height !== Math.round(h*d)) {
        canvas.width = Math.round(w*d)
        canvas.height = Math.round(h*d)
      }
      ctx.setTransform(d,0,0,d,0,0)
      ctx.clearRect(0,0,w,h)
      const t = motion.matches ? 1 : Math.min(1,(now-start)/1050)
      pointer += (target-pointer)*.11
      strength = motion.matches ? 0 : strength + ((hover ? 1 : 0)-strength)*.095
      const sweep = 1 - Math.pow(1-t,4)
      const paint = ctx.createLinearGradient(0,0,w,0)
      for (const [pos,color] of [[0,'#009cff00'],[.16,'#007ed9'],[.37,'#02d9ff'],[.55,'#58fff5'],[.72,'#00bcff'],[.88,'#0072d8'],[1,'#00aaff00']] as const)
        paint.addColorStop(pos,color)
      ctx.strokeStyle = paint
      ctx.globalCompositeOperation = 'lighter'
      const tau = 2*Math.PI
      const count = 48
      const mix = from ? (1 - Math.cos(Math.PI * Math.min(1,t*1.35))) / 2 : 1
      const scale = from ? 1 : sweep
      const phaseOffset = from ? 0 : (1-sweep)*3
      for (let j=0;j<count;j++) {
        const f=j/(count-1), offset=f-.5
        ctx.globalAlpha=(.28+.51*Math.pow(2*offset,4))*scale
        ctx.lineWidth=j%12===0 ? 1.15 : .65
        ctx.beginPath()
        for (let i=0;i<=240;i++) {
          const x=i/240
          const a=Math.sin(Math.PI*x)**2
          const pulse=strength*Math.exp(-((x-pointer)**2)*70)
          const phase=phaseOffset + .82*pulse
          const point=(shape: Mode) => {
            if(shape==='call'){
              const angle=tau*x+phase
              const r=(.32+.11*offset+.06*Math.sin(3*angle+f*3)+.025*Math.cos(5*angle+f*4))*h*scale
              return [w/2+r*Math.cos(angle),h/2+r*Math.sin(angle)]
            }
            const y = shape==='audio'
              ? Math.sin(tau*x*5+offset+phase)*(.58+.38*Math.cos(tau*x*3))*a*(1+offset)
              : a*(.64*Math.sin(tau*(2.18*x-.39)+offset*3.4+phase)
                  +.32*Math.sin(tau*(3.52*x-.53)-offset*2.7)+.33*offset)
            return [w*x,h*(.50+scale*.40*y*(1+pulse*.29))]
          }
          const [px,py]=point(mode)
          if (from && mix<1) {
            const [sx,sy]=point(from)
            ctx.lineTo(sx+(px-sx)*mix,sy+(py-sy)*mix)
          } else ctx.lineTo(px,py)
        }
        ctx.stroke()
      }
      if (!motion.matches && (t<1 || Math.abs(target-pointer)>.001 || Math.abs((hover?1:0)-strength)>.002))
        frame=requestAnimationFrame(draw)
    }
    const schedule=()=>{ if(!frame) frame=requestAnimationFrame(draw) }
    const move=(e:PointerEvent)=>{hover=true;target=e.offsetX/canvas.clientWidth;schedule()}
    const leave=()=>{hover=false;schedule()}
    const resize=new ResizeObserver(schedule)
    resize.observe(canvas)
    motion.addEventListener('change',schedule)
    canvas.addEventListener('pointermove',move)
    canvas.addEventListener('pointerleave',leave)
    schedule()
    return ()=>{
      previous = {mode, at: performance.now()}
      cancelAnimationFrame(frame)
      resize.disconnect()
      motion.removeEventListener('change',schedule)
      canvas.removeEventListener('pointermove',move)
      canvas.removeEventListener('pointerleave',leave)
    }
  },[mode])
  return <canvas aria-hidden="true" ref={ref} className={'signal signal-'+mode} />
}
