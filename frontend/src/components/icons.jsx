// One line-icon set (lucide) at one size and stroke for navigation and tool tiles.
import {
  Atom, BadgeCheck, BookOpenText, Box, ClipboardList, Dna, FileText, FlaskConical, FolderOpen, Globe2, Home,
  Languages, Layers, LayoutDashboard, LibraryBig, Lock, MessageCircle, Mic, Orbit, PenLine, Settings, Sigma, Sparkles,
  SquareStack, Star, Sprout, Bike, User, Users, Activity, CircleHelp, Gauge, Award, Flame, Volume2, VolumeX,
} from 'lucide-react'

const BY_ROUTE = {
  '/': Home, '/teacher': LayoutDashboard, '/classes': Users, '/review': BadgeCheck, '/glossary': BookOpenText,
  '/lesson': PenLine, '/worksheet': ClipboardList, '/student': Gauge, '/assistant': MessageCircle, '/quiz': CircleHelp,
  '/flashcards': SquareStack, '/explore3d': Box, '/model-generator': Sparkles, '/stem': Atom, '/sims': Activity,
  '/village': Sprout, '/village-sims': Bike, '/chemlab': FlaskConical, '/translate': Languages, '/livetalk': Mic,
  '/summarize': FileText, '/materials': LibraryBig, '/saved': Star, '/settings': Settings, '/account': User,
  '/status': Gauge,
}
const BY_SUBJECT = { Chemistry: FlaskConical, Biology: Dna, Physics: Atom, 'Science / Geography': Orbit,
  'Geography / Science': Globe2, Maths: Sigma, Mathematics: Sigma }

export function RouteIcon({ to, size = 16, className = '' }) {
  const Icon = BY_ROUTE[to] || Layers
  return <Icon size={size} strokeWidth={1.5} aria-hidden="true" className={className} />
}

export function SubjectIcon({ subject, size = 40 }) {
  const Icon = BY_SUBJECT[subject] || Box
  return <Icon size={size} strokeWidth={1.25} aria-hidden="true" />
}

export { Award, Flame, Lock, Star, Volume2, VolumeX, Mic, FolderOpen }
