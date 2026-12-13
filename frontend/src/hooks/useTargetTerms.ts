import type { TargetKind, TargetPeriod, TargetRules } from '@/types/api'

/**
 * How a target is named and described, the same everywhere it appears: the progress
 * cards, the settings list, and the final reports.
 */
export function useTargetTerms() {
  function plural(word: string, n: number): string {
    return n === 1 ? word : `${word}s`
  }

  /** Its name, or its kind when it has none. */
  function targetLabel(kind: TargetKind, name: string | null): string {
    return name || (kind === 'learning' ? 'Learning' : 'Training')
  }

  /** The thing being counted, e.g. "2 exercises" or "1 learning post". */
  function unitCount(kind: TargetKind, n: number): string {
    return kind === 'learning' ? `${n} learning ${plural('post', n)}` : `${n} ${plural('exercise', n)}`
  }

  /** The bar each item has to clear, e.g. "45 min", "from 20 min" or "3+ points". */
  function bar(kind: TargetKind, rules: TargetRules): string {
    if (kind === 'learning') return `${rules.min_points}+ ${plural('point', rules.min_points)}`
    const minutes = Object.values(rules.sports)
      .map((rule) => rule.min_minutes)
      .filter((value): value is number => value !== null)
    const lowest = Math.min(rules.default_min_minutes, ...minutes)
    const allSame = minutes.every((value) => value === rules.default_min_minutes)
    return `${allSame ? '' : 'from '}${lowest} min`
  }

  /** "2 per week · 45 min" — the short form for lists and reports. */
  function shortTerms(kind: TargetKind, count: number, period: TargetPeriod, rules: TargetRules): string {
    return `${count} per ${period} · ${bar(kind, rules)}`
  }

  function periodLabel(period: TargetPeriod): string {
    return period === 'week' ? 'this week' : period === 'month' ? 'this month' : 'this year'
  }

  return { plural, targetLabel, unitCount, bar, shortTerms, periodLabel }
}
