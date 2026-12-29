import { Circle, Check, LoaderCircle, Sparkles, NotebookPen } from "lucide-react";
const icons = { Circle, Check, LoaderCircle, Sparkles, NotebookPen };
export function Icon({ name, size }: { name: keyof typeof icons; size: number }) {
  const Glyph = icons[name];
  return <Glyph size={size} aria-hidden={true} />;
}
