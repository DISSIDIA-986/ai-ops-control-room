import { describe, it, expect } from 'vitest'
import { formatDateTime, formatDateShort } from './utils'

describe('formatDateTime', () => {
  it('returns — for null/undefined', () => {
    expect(formatDateTime(null)).toBe('—')
    expect(formatDateTime(undefined)).toBe('—')
    expect(formatDateTime('')).toBe('—')
  })

  it('treats naive ISO strings as UTC and converts to local time', () => {
    // "2026-03-30T20:30:00" is a naive string (no timezone).
    // parseUTC appends Z so JS treats it as UTC.
    const result = formatDateTime('2026-03-30T20:30:00')
    const expected = new Date('2026-03-30T20:30:00Z').toLocaleString()
    expect(result).toBe(expected)
  })

  it('preserves Z-suffixed UTC strings', () => {
    const result = formatDateTime('2026-03-30T20:30:00Z')
    const expected = new Date('2026-03-30T20:30:00Z').toLocaleString()
    expect(result).toBe(expected)
  })

  it('handles microseconds from Pydantic', () => {
    const result = formatDateTime('2026-03-30T20:30:00.123456')
    const expected = new Date('2026-03-30T20:30:00.123456Z').toLocaleString()
    expect(result).toBe(expected)
  })

  it('preserves positive UTC offset strings', () => {
    const result = formatDateTime('2026-03-30T20:30:00+05:30')
    const expected = new Date('2026-03-30T20:30:00+05:30').toLocaleString()
    expect(result).toBe(expected)
  })

  it('preserves negative UTC offset strings', () => {
    const result = formatDateTime('2026-03-30T20:30:00-06:00')
    const expected = new Date('2026-03-30T20:30:00-06:00').toLocaleString()
    expect(result).toBe(expected)
  })

  it('naive and Z-suffixed produce the same output (the core fix)', () => {
    // This is THE test that proves the bug is fixed.
    // Before the fix, naive "20:30" would show as 8:30 PM local (wrong).
    // After the fix, both should produce the same local time.
    const naive = formatDateTime('2026-03-30T20:30:00')
    const withZ = formatDateTime('2026-03-30T20:30:00Z')
    expect(naive).toBe(withZ)
  })
})

describe('formatDateShort', () => {
  it('returns empty string for null/undefined', () => {
    expect(formatDateShort(null)).toBe('')
    expect(formatDateShort(undefined)).toBe('')
  })

  it('formats naive ISO string to short local date', () => {
    const result = formatDateShort('2026-03-30T20:30:00')
    // Should contain month abbreviation and day number
    expect(result).toMatch(/\w{3}/)
    expect(result).toMatch(/\d/)
  })

  it('naive and Z-suffixed produce the same output', () => {
    const naive = formatDateShort('2026-03-30T20:30:00')
    const withZ = formatDateShort('2026-03-30T20:30:00Z')
    expect(naive).toBe(withZ)
  })
})
