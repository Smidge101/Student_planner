export const START_TOUR_EVENT = 'studywebplanner:start-tour'

/** Replay the guided tour (used by the Help page). */
export function startTour() {
  window.dispatchEvent(new Event(START_TOUR_EVENT))
}
