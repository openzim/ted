import { describe, expect, it } from 'vitest'
import { suggestTalks } from './related'
import { makeTalk } from '@/testing/fixtures'

function slugs(talks: { slug: string }[]): string[] {
  return talks.map((talk) => talk.slug)
}

describe('suggestTalks', () => {
  const talks = [
    makeTalk('1', { topics: ['technology', 'origami'] }),
    makeTalk('2', { topics: ['technology'] }),
    makeTalk('3', { topics: ['technology', 'origami', 'art'] }),
    makeTalk('4', { topics: ['cooking'] }),
    makeTalk('5', { topics: ['technology', 'art'] }),
    makeTalk('6', { topics: [] })
  ]
  const current = { slug: 'talk_1', topics: ['technology', 'origami'] }

  it("puts TED's picks first, in TED's order", () => {
    expect(slugs(suggestTalks(current, ['talk_4', 'talk_2'], talks, 2))).toEqual([
      'talk_4',
      'talk_2'
    ])
  })

  it('never suggests the talk itself, nor a talk twice', () => {
    const suggestions = suggestTalks(current, ['talk_1', 'talk_3', 'talk_3'], talks, 10)
    expect(slugs(suggestions)).toEqual(['talk_3', 'talk_2', 'talk_5'])
  })

  it('ignores picks which are not in the ZIM', () => {
    expect(slugs(suggestTalks(current, ['gone'], talks, 1))).toEqual(['talk_3'])
  })

  it('completes with talks sharing topics, the rarest topics weighing most', () => {
    // talk 3 shares origami, which only two talks have; 2 and 5 only technology
    expect(slugs(suggestTalks(current, [], talks, 3))).toEqual(['talk_3', 'talk_2', 'talk_5'])
  })

  it('does not suggest talks which have nothing in common', () => {
    const suggestions = suggestTalks(current, [], talks, 10)
    expect(slugs(suggestions)).not.toContain('talk_4')
    expect(slugs(suggestions)).not.toContain('talk_6')
  })

  it('gives as many as asked for at most', () => {
    expect(suggestTalks(current, ['talk_2', 'talk_3', 'talk_4'], talks, 2)).toHaveLength(2)
    expect(suggestTalks(current, [], talks, 0)).toEqual([])
  })

  it('has nothing to add for a talk without topic', () => {
    expect(suggestTalks({ slug: 'talk_6', topics: [] }, ['talk_2'], talks, 5)).toHaveLength(1)
    expect(suggestTalks({ slug: 'talk_6', topics: [] }, [], talks, 5)).toEqual([])
  })
})
