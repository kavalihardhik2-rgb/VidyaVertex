// STEM Lab rewards. Logged-in students earn XP on the server (/api/gamification/profile);
// guests keep a tally on this device so the game still works without an account.
const KEY = 'vidya.stemRewards'
export const XP_PER_CORRECT = 10
export const REWARDS_EVENT = 'vidya:rewards'

const empty = () => ({ xp: 0, rounds: 0, perfect: 0, topics: [], villageCorrect: 0 })

export function localRewards() {
  try {
    return { ...empty(), ...JSON.parse(localStorage.getItem(KEY) || '{}') }
  } catch {
    return empty()
  }
}

/** Add a finished round to the device tally and tell any rewards card to refresh. */
export function awardLocal({ kind, topic, score, total }) {
  const r = localRewards()
  r.xp += score * XP_PER_CORRECT
  if (kind === 'village_check') {
    r.villageCorrect += score
  } else {
    r.rounds += 1
    if (total > 0 && score === total) r.perfect += 1
    if (topic && !r.topics.includes(topic)) r.topics = [...r.topics, topic].slice(-200)
  }
  try {
    localStorage.setItem(KEY, JSON.stringify(r))
  } catch {
    /* storage full or blocked: rewards are optional */
  }
  notifyRewards()
}

export function notifyRewards() {
  window.dispatchEvent(new Event(REWARDS_EVENT))
}

/** Same shape as the server profile's STEM part, so one card can show either. */
export function localProfile() {
  const r = localRewards()
  const level = Math.floor(r.xp / 100) + 1
  return {
    experience: r.xp,
    level,
    next_level_experience: level * 100,
    local: true,
    stem: { experience: r.xp, rounds: r.rounds, perfect_rounds: r.perfect, topics: r.topics.length, village_correct: r.villageCorrect },
    badges: [
      { id: 'lab-starter', name: 'Lab Starter', earned: r.rounds > 0 },
      { id: 'sharp-mind', name: 'Sharp Mind', earned: r.perfect > 0 },
      { id: 'topic-hopper', name: 'Topic Hopper', earned: r.topics.length >= 5 },
      { id: 'village-scientist', name: 'Village Scientist', earned: r.villageCorrect >= 3 },
    ],
  }
}

/** 1–3 stars for a round. */
export const starsFor = (score, total) => (total <= 0 ? 0 : score === total ? 3 : score / total >= 0.6 ? 2 : score > 0 ? 1 : 0)
