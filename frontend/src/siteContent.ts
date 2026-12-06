// Content for the welcome page's "About the creator" section.
// Edit this file to change what visitors see. Sections with empty values are
// hidden automatically, so nothing half-filled ever shows up on the live site.

export const CREATOR = {
  /** Shown as "Hi! I'm {name}". Leave empty to hide the whole About section. */
  name: 'Lauren Goff',
  /** One short line under your name, e.g. "Computer Science student at …". */
  tagline: 'Computer Science student at Southern Illinois University Edwardsville',
  /** One or two short paragraphs about you and why you built StudyWebPlanner. */
  bio: [
    "I'm a junior at SIUE who loves design and learning, and I know firsthand how overwhelming college can feel. For a long time, I struggled to manage my time and keep track of what was due, and that stress followed me everywhere.",
    "That's why I built StudyWebPlanner. Not just for me, but for every student who has ever felt buried under deadlines. I've heard so many stories just like mine, and I wanted to create something that makes staying on top of school feel lighter, more rewarding, and even a little fun. If this helps even one student breathe a little easier, it was worth every line of code.",
  ] as string[],
  /** Full profile URLs. Empty = that button is hidden. */
  linkedin: 'https://www.linkedin.com/in/lauren-goff020/',
  github: 'https://github.com/Smidge101',
  /**
   * Optional photo: put a square image (e.g. me.jpg, about 400x400) in
   * frontend/public/ and write '/me.jpg' here. Empty = your initials are shown.
   */
  photo: '/lauren.jpg',
}

/** Link to the code, shown in the footer. */
export const SOURCE_CODE_URL = 'https://github.com/Smidge101/Student_planner'
