import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useMe, useUpdateProfile } from '../auth'
import { START_TOUR_EVENT } from '../tour'

/** A step points at an element marked `data-tour="…"` on the given page.
 *  Without a target (or if it isn't on screen) the card sits in the middle. */
type Step = { path: string; target?: string; title: string; text: string }

const STEPS: Step[] = [
  {
    path: '/dashboard',
    title: 'Welcome to StudyWebPlanner!',
    text: "Here's a one-minute tour of where everything is. You can skip it anytime and replay it from Help.",
  },
  {
    path: '/dashboard', target: 'xp', title: 'Earn XP and level up',
    text: 'Finishing homework, quizzes, exams, events and focus sessions earns XP. Fill the bar to level up and unlock badges.',
  },
  {
    path: '/dashboard', target: 'tasks', title: "What's due next",
    text: 'Your upcoming tasks show here. Tick the circle when you finish one to collect its XP.',
  },
  {
    path: '/dashboard', target: 'theme', title: 'Make it yours',
    text: 'Pick a color and switch to dark mode anytime.',
  },
  {
    path: '/classes', target: 'add-class', title: 'Add your classes',
    text: 'Press Add class to give a class a name, a color and its weekly meeting times. They show up on your calendar every week.',
  },
  {
    path: '/classes', target: 'class-card', title: 'Open a class to add work',
    text: 'Click a class to add homework, quizzes and exams with due dates. Each one can email you a reminder before it is due.',
  },
  {
    path: '/calendar', target: 'calendar', title: 'Your week at a glance',
    text: 'Class times, due dates and your own events in one place. Switch between Month and Week at the top.',
  },
  {
    path: '/calendar', target: 'add-event', title: 'Add events',
    text: 'Study groups, office hours, club meetings: add them here. Mark one done afterwards for 20 XP.',
  },
  {
    path: '/pomodoro', target: 'timer', title: 'Focus with Pomodoro',
    text: 'Choose your focus and break times, then press Start. Every finished focus block earns XP.',
  },
  {
    path: '/dashboard', target: 'nav-help', title: 'Need help later?',
    text: 'Help has short guides and a way to report a bug. You can replay this tour from there anytime. Have fun!',
  },
]

const PAD = 8 // space around the highlighted element
const GAP = 14 // space between the element and the card

/** Shows the guided tour once for each new account (demo ones too). */
export default function Tour() {
  const { data: me } = useMe()
  const { mutate: saveProfile } = useUpdateProfile()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [index, setIndex] = useState<number | null>(null)
  const autoStarted = useRef(false)

  useEffect(() => {
    if (me && !me.profile.tour_done && !autoStarted.current) {
      autoStarted.current = true
      setIndex(0)
    }
  }, [me])

  useEffect(() => {
    const start = () => setIndex(0)
    window.addEventListener(START_TOUR_EVENT, start)
    return () => window.removeEventListener(START_TOUR_EVENT, start)
  }, [])

  const step = index === null ? null : STEPS[index]

  // Go to the page this step is about.
  useEffect(() => {
    if (step && pathname !== step.path) navigate(step.path)
  }, [step, pathname, navigate])

  const finish = useCallback(
    (whereTo?: string) => {
      setIndex(null)
      if (me && !me.profile.tour_done) saveProfile({ tour_done: true })
      if (whereTo) navigate(whereTo)
    },
    [me, saveProfile, navigate],
  )

  if (!step || index === null || pathname !== step.path) return null
  return (
    <TourStep
      key={index}
      step={step}
      index={index}
      onBack={() => setIndex(index - 1)}
      onNext={() => (index === STEPS.length - 1 ? finish('/dashboard') : setIndex(index + 1))}
      onSkip={() => finish()}
    />
  )
}

function TourStep({ step, index, onBack, onNext, onSkip }: {
  step: Step
  index: number
  onBack: () => void
  onNext: () => void
  onSkip: () => void
}) {
  const rect = useTargetRect(step.target)
  const cardRef = useRef<HTMLDivElement>(null)
  const nextRef = useRef<HTMLButtonElement>(null)
  const last = index === STEPS.length - 1

  useEffect(() => nextRef.current?.focus(), [])

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape') {
      event.preventDefault()
      onSkip()
    } else if (event.key === 'Tab') {
      // Keep keyboard focus inside the card while the tour is open.
      const buttons = Array.from(cardRef.current?.querySelectorAll('button') ?? [])
      const at = buttons.indexOf(document.activeElement as HTMLButtonElement)
      const nextAt = (at + (event.shiftKey ? -1 : 1) + buttons.length) % buttons.length
      event.preventDefault()
      buttons[nextAt]?.focus()
    }
  }

  return (
    <div className={`tour${rect ? '' : ' tour-dim'}`} onKeyDown={onKeyDown}>
      {rect && (
        <div
          className="tour-spotlight"
          aria-hidden="true"
          style={{ top: rect.top - PAD, left: rect.left - PAD, width: rect.width + PAD * 2, height: rect.height + PAD * 2 }}
        />
      )}
      <div
        ref={cardRef}
        className="tour-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        aria-describedby="tour-text"
        style={cardPosition(rect)}
      >
        <p className="tour-count">{index + 1} of {STEPS.length}</p>
        <h2 id="tour-title">{step.title}</h2>
        <p id="tour-text">{step.text}</p>
        <div className="tour-dots" aria-hidden="true">
          {STEPS.map((_, i) => <span key={i} className={i === index ? 'active' : ''} />)}
        </div>
        <div className="tour-actions">
          {!last && <button className="link-button" onClick={onSkip}>Skip tour</button>}
          {index > 0 && <button className="btn btn-ghost btn-sm" onClick={onBack}>Back</button>}
          <button ref={nextRef} className="btn btn-primary btn-sm" onClick={onNext}>
            {index === 0 ? 'Show me around' : last ? 'Done' : 'Next'}
          </button>
        </div>
      </div>
    </div>
  )
}

/** Finds `[data-tour=target]` (waiting a moment for the page to load),
 *  scrolls it into view and follows it every frame, so the highlight stays
 *  put while the page scrolls, resizes or finishes loading. */
function useTargetRect(target?: string) {
  const [rect, setRect] = useState<DOMRect | null>(null)

  useLayoutEffect(() => {
    if (!target) return
    let element: Element | null = null
    let frame = 0
    let last = ''
    const started = performance.now()

    const tick = () => {
      if (!element || !element.isConnected) {
        element = document.querySelector(`[data-tour="${target}"]`)
        if (element) {
          // Tall things (a whole calendar) scroll to their top, small ones to the middle.
          const tall = element.getBoundingClientRect().height > window.innerHeight * 0.6
          element.scrollIntoView({ block: tall ? 'start' : 'center', behavior: 'smooth' })
        } else if (performance.now() - started > 2000) {
          return // not on this page: the card stays in the middle
        }
      }
      if (element) {
        const r = element.getBoundingClientRect()
        const key = `${r.top},${r.left},${r.width},${r.height}`
        if (key !== last) {
          last = key
          setRect(r)
        }
      }
      frame = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(frame)
  }, [target])

  return rect
}

/** Put the card beside, below or above the highlighted element, on screen. */
function cardPosition(rect: DOMRect | null): CSSProperties {
  if (!rect) return { top: '50%', left: '50%', transform: 'translate(-50%, -50%)' }
  const vw = window.innerWidth
  const vh = window.innerHeight
  const width = Math.min(340, vw - 32)
  const clampLeft = (x: number) => Math.max(16, Math.min(x, vw - width - 16))
  const clampTop = (y: number) => Math.max(16, Math.min(y, vh - 260))

  // Small things on the left (sidebar links): put the card to their right.
  if (rect.width < 260 && rect.right + GAP + width + 16 < vw && rect.left < vw / 3) {
    return { left: rect.right + PAD + GAP, top: clampTop(rect.top - 20) }
  }
  const left = clampLeft(rect.left + rect.width / 2 - width / 2)
  if (vh - rect.bottom > 240) return { left, top: rect.bottom + PAD + GAP }
  if (rect.top > 240) return { left, bottom: vh - rect.top + PAD + GAP }
  return { left, bottom: 16 } // the element fills the screen: card on top of it
}
