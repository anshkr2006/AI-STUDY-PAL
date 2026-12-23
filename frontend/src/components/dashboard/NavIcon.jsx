import {
  BookOpen,
  BookOpenCheck,
  Brain,
  CalendarDays,
  ClipboardCheck,
  Clock,
  Compass,
  FileQuestion,
  FileText,
  LayoutDashboard,
  Mic,
  RotateCw,
  ScanSearch,
  Settings,
  Sparkles,
  Target,
} from "lucide-react";

const ICON_MAP = {
  overview: LayoutDashboard,
  readiness: ClipboardCheck,
  subjects: BookOpen,
  materials: FileText,
  syllabus: ScanSearch,
  pyq: FileQuestion,
  mentor: Sparkles,
  quizzes: Target,
  adaptive: Brain,
  mistakes: BookOpenCheck,
  "mock-exams": Clock,
  "exam-priorities": Compass,
  planner: CalendarDays,
  viva: Mic,
  revision: RotateCw,
  settings: Settings,
};

export function NavIcon({ id, className = "h-4 w-4 shrink-0" }) {
  const Icon = ICON_MAP[id] || LayoutDashboard;
  return <Icon className={className} aria-hidden="true" strokeWidth={1.9} />;
}
