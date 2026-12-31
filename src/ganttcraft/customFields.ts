/**
 * Task Custom Fields (up to 30 per project) & safe MS Project formula engine.
 *
 * Implements a zero-eval recursive-descent parser and evaluator matching the
 * Microsoft Project custom field function library: Conversion, Date/Time &
 * Project Calendar, Math, Text, and General/Conditional functions.
 */

import type { DurationUnit, ProjectData, TaskItem } from './types';
import { addWorkingDaysToDate } from './scheduler';

export interface CustomFieldEvalContext {
  hoursPerDay?: number;
  daysPerWeek?: number;
  workingWeekdays?: number[];
}

export const MAX_CUSTOM_FIELDS = 30;
export const CUSTOM_FIELD_NAME_RE = /^[A-Za-z][A-Za-z0-9_ ]{0,49}$/;

export type CustomFieldType = 'date' | 'duration' | 'text' | 'flag' | 'number';

export type SummaryRowAction =
  | 'none'
  | 'formula'
  | 'sum'
  | 'average'
  | 'min'
  | 'max'
  | 'count'
  | 'any_yes'
  | 'all_yes';

export const SUMMARY_ROW_ACTION_OPTIONS: { value: SummaryRowAction; label: string }[] = [
  { value: 'none', label: 'None (Blank)' },
  { value: 'formula', label: 'Compute Using Formula' },
  { value: 'sum', label: 'Sum (Total of Subtasks)' },
  { value: 'average', label: 'Average (Mean of Subtasks)' },
  { value: 'min', label: 'Minimum (Lowest / Earliest Subtask)' },
  { value: 'max', label: 'Maximum (Highest / Latest Subtask)' },
  { value: 'count', label: 'Count (Number of Subtasks)' },
  { value: 'any_yes', label: 'Any Yes (Yes if Any Subtask is Yes)' },
  { value: 'all_yes', label: 'All Yes (Yes if Every Subtask is Yes)' },
];

export interface CustomFieldDef {
  fieldId: string;
  name: string;
  fieldType: CustomFieldType;
  formula: string;
  summaryAction?: SummaryRowAction;
}

export const CUSTOM_FIELD_TYPE_OPTIONS: { value: CustomFieldType; label: string }[] = [
  { value: 'date', label: 'Date' },
  { value: 'duration', label: 'Duration' },
  { value: 'text', label: 'Text' },
  { value: 'flag', label: 'Flag' },
  { value: 'number', label: 'Number' },
];

export const RESERVED_FIELD_NAMES = new Set<string>([
  'id', 'uid', 'unique id', 'wbs', 'name', 'task name',
  'duration', 'duration days', 'duration minutes', 'actual duration', 'remaining duration', 'baseline duration',
  'start', 'finish', 'early start', 'early finish', 'late start', 'late finish',
  'actual start', 'actual finish', 'baseline start', 'baseline finish', 'deadline',
  'constraint', 'constraint type', 'constraint date',
  'slack', 'total slack', 'free slack',
  'percent complete', '% complete',
  'predecessors', 'successors', 'priority',
  'resources', 'resource names',
  'work', 'actual work', 'remaining work', 'fixed cost', 'cost',
  'notes', 'outline level', 'outline number',
  'summary', 'milestone', 'critical', 'missed deadline', 'leveling delay',
  'schedule mode', 'effort driven', 'active', 'type', 'calendar',
  'project', 'project name', 'project start', 'project finish', 'status date',
  'hours per day', 'minutes per day', 'title', 'author', 'company',
  'text', 'date', 'flag', 'number',
  'true', 'false', 'yes', 'no', 'null', 'empty', 'and', 'or', 'not', 'xor', 'mod',
]);

export const SUGGESTED_TASK_FIELDS = [
  '[ID]', '[WBS]', '[Task Name]', '[Duration]', '[Start]', '[Finish]',
  '[% Complete]', '[Priority]', '[Total Slack]', '[Free Slack]', '[Work]',
  '[Resources]', '[Critical]', '[Milestone]', '[Summary]', '[Deadline]',
  '[Baseline Start]', '[Baseline Finish]', '[Baseline Duration]', '[Fixed Cost]',
  '[Notes]', '[Project Start]', '[Project Finish]', '[Status Date]',
];

export const SUGGESTED_FUNCTIONS: { category: string; items: string[] }[] = [
  { category: 'Conditional', items: ['IIf(cond, true, false)', 'Switch(c1, v1, c2, v2)', 'Choose(idx, v1, v2)', 'Nz(val, fallback)'] },
  { category: 'Project / Date', items: ['ProjDateDiff([Start], [Finish])', 'ProjDateAdd([Start], "2d")', 'ProjDateSub([Finish], "1d")', 'ProjDateConv([Start])', 'ProjDurValue([Duration])', 'ProjDurConv([Duration], "h")', 'DateDiff("d", [Start], [Finish])', 'DateAdd("d", 5, [Start])', 'DatePart("m", [Start])', 'Year([Start])', 'Month([Start])', 'Day([Start])', 'Weekday([Start])', 'Now()'] },
  { category: 'Conversion', items: ['CInt(x)', 'CDbl(x)', 'CStr(x)', 'CDate(x)', 'CBool(x)', 'CCur(x)', 'Val(s)', 'Asc(s)', 'Chr(n)', 'IsDate(x)', 'IsNull(x)', 'IsNumeric(x)'] },
  { category: 'Math', items: ['Abs(x)', 'Round(x, 2)', 'Int(x)', 'Fix(x)', 'Sgn(x)', 'Sqr(x)', 'Log(x)', 'Exp(x)', 'Sin(x)', 'Cos(x)', 'Tan(x)', 'Atn(x)', 'Min(a, b)', 'Max(a, b)'] },
  { category: 'Text', items: ['Len(s)', 'Left(s, n)', 'Right(s, n)', 'Mid(s, start, len)', 'Trim(s)', 'UCase(s)', 'LCase(s)', 'InStr(s, sub)', 'InStrRev(s, sub)', 'Replace(s, find, repl)', 'StrComp(s1, s2)', 'StrReverse(s)', 'Format(x, fmt)'] },
];

export function nextCustomFieldId(existing: CustomFieldDef[]): string {
  const used = new Set(existing.map((c) => c.fieldId));
  for (let i = 1; i <= MAX_CUSTOM_FIELDS; i += 1) {
    const id = `cf${i}`;
    if (!used.has(id)) return id;
  }
  return `cf${existing.length + 1}`;
}

export function validateCustomFieldName(
  name: string,
  existing: CustomFieldDef[],
  editingId?: string | null,
): string | null {
  const cleaned = name.trim();
  if (!cleaned) return 'Custom Field Name is required.';
  if (cleaned.length > 50) return 'Custom Field Name must be 50 characters or fewer.';
  if (!CUSTOM_FIELD_NAME_RE.test(cleaned)) {
    return 'Name must start with a letter and contain only letters, numbers, spaces, or underscores.';
  }
  if (cleaned.includes('  ')) return 'Custom Field Name cannot contain consecutive spaces.';
  const low = cleaned.toLowerCase();
  if (RESERVED_FIELD_NAMES.has(low)) {
    return `'${cleaned}' is a reserved project field name. Choose a different name.`;
  }
  for (const cf of existing) {
    if (editingId && cf.fieldId === editingId) continue;
    if (cf.name.trim().toLowerCase() === low) {
      return `A custom field named '${cf.name}' already exists in this project.`;
    }
  }
  return null;
}

export class FormulaError extends Error {}

type TokKind = 'NUM' | 'STR' | 'DATE' | 'FIELD' | 'IDENT' | 'OP' | 'LPAREN' | 'RPAREN' | 'COMMA' | 'EOF';
interface Tok {
  kind: TokKind;
  value: unknown;
  pos: number;
}

type AstNode =
  | { type: 'lit'; value: unknown }
  | { type: 'field'; name: string }
  | { type: 'unop'; op: string; arg: AstNode }
  | { type: 'binop'; op: string; left: AstNode; right: AstNode }
  | { type: 'call'; name: string; args: AstNode[] };

function parseDate(val: unknown): Date | null {
  if (val === null || val === undefined || val === '') return null;
  if (val instanceof Date) return Number.isNaN(val.getTime()) ? null : val;
  if (typeof val === 'number') {
    const d = new Date(Date.UTC(1899, 11, 30) + val * 86400000);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  const s = String(val).trim();
  if (!s) return null;
  const iso = s.replace(' ', 'T');
  const d = new Date(iso);
  if (!Number.isNaN(d.getTime())) return d;
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/.exec(s);
  if (m) {
    let yr = Number(m[3]);
    if (yr < 100) yr += 2000;
    return new Date(yr, Number(m[1]) - 1, Number(m[2]));
  }
  return null;
}

function toNum(val: unknown, def = 0): number {
  if (val === null || val === undefined || val === '') return def;
  if (typeof val === 'boolean') return val ? -1 : 0;
  if (typeof val === 'number') return Number.isFinite(val) ? val : def;
  if (val instanceof Date) return (val.getTime() - Date.UTC(1899, 11, 30)) / 86400000;
  const s = String(val).trim().replace(/[$,]/g, '');
  if (!s) return def;
  if (s.endsWith('%')) {
    const n = Number(s.slice(0, -1));
    return Number.isFinite(n) ? n : def;
  }
  const n = Number(s);
  return Number.isFinite(n) ? n : def;
}

function isNumeric(val: unknown): boolean {
  if (typeof val === 'boolean' || val === null || val === undefined) return false;
  if (typeof val === 'number') return Number.isFinite(val);
  const s = String(val).trim().replace(/,/g, '');
  return s !== '' && Number.isFinite(Number(s));
}

function toBool(val: unknown): boolean {
  if (val === null || val === undefined) return false;
  if (typeof val === 'boolean') return val;
  if (typeof val === 'number') return val !== 0;
  const s = String(val).trim().toLowerCase();
  if (s === '' || s === '0' || s === 'false' || s === 'no' || s === 'null') return false;
  if (s === 'true' || s === 'yes' || s === '-1' || s === '1') return true;
  return Boolean(s);
}

function fmtIsoDate(d: Date, forceTime = false): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  const base = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  if (forceTime || d.getHours() !== 0 || d.getMinutes() !== 0) {
    return `${base} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }
  return base;
}

function toStr(val: unknown): string {
  if (val === null || val === undefined) return '';
  if (typeof val === 'boolean') return val ? 'True' : 'False';
  if (val instanceof Date) return fmtIsoDate(val);
  if (typeof val === 'number' && Number.isInteger(val)) return String(val);
  return String(val);
}

const DUR_RE = /^\s*([+-]?\d+(?:\.\d+)?)\s*(min|mins|minute|minutes|m|hr|hrs|hour|hours|h|day|days|d|wk|wks|week|weeks|w|mon|mo)?\s*$/i;

function parseDurationMinutes(val: unknown, hoursPerDay = 8, daysPerWeek = 5): number {
  if (val === null || val === undefined || val === '') return 0;
  if (typeof val === 'number') return val;
  const m = DUR_RE.exec(String(val).trim());
  if (!m) return toNum(val, 0);
  const amount = Number(m[1]);
  const unit = (m[2] || 'm').toLowerCase();
  const mpd = Math.max(1, hoursPerDay * 60);
  if (unit.startsWith('m') && unit !== 'mon' && unit !== 'mo') return amount;
  if (unit.startsWith('h')) return amount * 60;
  if (unit.startsWith('d')) return amount * mpd;
  if (unit.startsWith('w')) return amount * mpd * Math.max(1, daysPerWeek);
  if (unit === 'mon' || unit === 'mo') return amount * mpd * 20;
  return amount;
}

function workingMinutesBetween(d1: Date, d2: Date, hoursPerDay = 8): number {
  const mpd = Math.max(1, hoursPerDay * 60);
  const sign = d1 <= d2 ? 1 : -1;
  const start = new Date(sign === 1 ? d1 : d2);
  const end = new Date(sign === 1 ? d2 : d1);
  let days = 0;
  const cur = new Date(start.getFullYear(), start.getMonth(), start.getDate());
  const endDay = new Date(end.getFullYear(), end.getMonth(), end.getDate());
  while (cur < endDay) {
    const wd = cur.getDay();
    if (wd !== 0 && wd !== 6) days += 1;
    cur.setDate(cur.getDate() + 1);
  }
  return sign * days * mpd;
}

function addWorkingMinutes(dt: Date, mins: number, hoursPerDay = 8): Date {
  const mpd = Math.max(1, hoursPerDay * 60);
  const dir = mins >= 0 ? 1 : -1;
  let rem = Math.abs(Math.round(mins));
  const cur = new Date(dt.getTime());
  while (rem >= mpd) {
    cur.setDate(cur.getDate() + dir);
    const wd = cur.getDay();
    if (wd !== 0 && wd !== 6) rem -= mpd;
  }
  if (rem > 0) {
    cur.setMinutes(cur.getMinutes() + dir * rem);
  }
  return cur;
}

function tokenize(src: string): Tok[] {
  let text = src.trim();
  if (text.startsWith('=')) text = text.slice(1).trimStart();
  const tokens: Tok[] = [];
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (/\s/.test(ch)) { i += 1; continue; }
    if (ch === '(') { tokens.push({ kind: 'LPAREN', value: '(', pos: i }); i += 1; continue; }
    if (ch === ')') { tokens.push({ kind: 'RPAREN', value: ')', pos: i }); i += 1; continue; }
    if (ch === ',') { tokens.push({ kind: 'COMMA', value: ',', pos: i }); i += 1; continue; }
    const two = text.slice(i, i + 2);
    if (two === '<=' || two === '>=' || two === '<>' || two === '!=') {
      tokens.push({ kind: 'OP', value: two, pos: i }); i += 2; continue;
    }
    if ('+-*/\\^&=<>'.includes(ch)) {
      tokens.push({ kind: 'OP', value: ch, pos: i }); i += 1; continue;
    }
    if (ch === '"' || ch === "'") {
      const quote = ch;
      let j = i + 1;
      let buf = '';
      while (j < text.length) {
        if (text[j] === quote) {
          if (text[j + 1] === quote) { buf += quote; j += 2; }
          else break;
        } else { buf += text[j]; j += 1; }
      }
      if (j >= text.length) throw new FormulaError(`Unterminated string literal at position ${i + 1}.`);
      tokens.push({ kind: 'STR', value: buf, pos: i });
      i = j + 1;
      continue;
    }
    if (ch === '#') {
      const j = text.indexOf('#', i + 1);
      if (j < 0) throw new FormulaError(`Unterminated date literal at position ${i + 1}.`);
      const dt = parseDate(text.slice(i + 1, j));
      if (!dt) throw new FormulaError(`Invalid date literal '#${text.slice(i + 1, j)}#'.`);
      tokens.push({ kind: 'DATE', value: dt, pos: i });
      i = j + 1;
      continue;
    }
    if (ch === '[') {
      const j = text.indexOf(']', i + 1);
      if (j < 0) throw new FormulaError(`Unterminated field reference at position ${i + 1}.`);
      const name = text.slice(i + 1, j).trim();
      if (!name) throw new FormulaError(`Empty field reference '[]' at position ${i + 1}.`);
      tokens.push({ kind: 'FIELD', value: name, pos: i });
      i = j + 1;
      continue;
    }
    if (/\d/.test(ch) || (ch === '.' && i + 1 < text.length && /\d/.test(text[i + 1]))) {
      let j = i;
      let dot = false;
      while (j < text.length && (/\d/.test(text[j]) || (text[j] === '.' && !dot))) {
        if (text[j] === '.') dot = true;
        j += 1;
      }
      tokens.push({ kind: 'NUM', value: Number(text.slice(i, j)), pos: i });
      i = j;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i;
      while (j < text.length && /[A-Za-z0-9_]/.test(text[j])) j += 1;
      tokens.push({ kind: 'IDENT', value: text.slice(i, j), pos: i });
      i = j;
      continue;
    }
    throw new FormulaError(`Unexpected character '${ch}' at position ${i + 1}.`);
  }
  tokens.push({ kind: 'EOF', value: null, pos: text.length });
  return tokens;
}

class Parser {
  private pos = 0;
  constructor(private readonly tokens: Tok[]) {}
  private peek(): Tok { return this.tokens[this.pos]; }
  private adv(): Tok { return this.tokens[this.pos++]; }
  private matchOp(ops: string[]): string | null {
    const t = this.peek();
    if (t.kind === 'OP' && ops.includes(String(t.value))) { this.adv(); return String(t.value); }
    if (t.kind === 'IDENT' && ops.includes(String(t.value).toLowerCase())) { this.adv(); return String(t.value).toLowerCase(); }
    return null;
  }
  parse(): AstNode {
    if (this.peek().kind === 'EOF') throw new FormulaError('Formula is empty.');
    const node = this.parseXor();
    if (this.peek().kind !== 'EOF') {
      const t = this.peek();
      throw new FormulaError(`Unexpected token '${String(t.value)}' at position ${t.pos + 1}.`);
    }
    return node;
  }
  private parseXor(): AstNode {
    let n = this.parseOr();
    while (this.matchOp(['xor'])) n = { type: 'binop', op: 'xor', left: n, right: this.parseOr() };
    return n;
  }
  private parseOr(): AstNode {
    let n = this.parseAnd();
    while (this.matchOp(['or'])) n = { type: 'binop', op: 'or', left: n, right: this.parseAnd() };
    return n;
  }
  private parseAnd(): AstNode {
    let n = this.parseNot();
    while (this.matchOp(['and'])) n = { type: 'binop', op: 'and', left: n, right: this.parseNot() };
    return n;
  }
  private parseNot(): AstNode {
    if (this.matchOp(['not'])) return { type: 'unop', op: 'not', arg: this.parseNot() };
    return this.parseCmp();
  }
  private parseCmp(): AstNode {
    let n = this.parseConcat();
    while (true) {
      const op = this.matchOp(['=', '<>', '!=', '<', '<=', '>', '>=']);
      if (!op) break;
      n = { type: 'binop', op, left: n, right: this.parseConcat() };
    }
    return n;
  }
  private parseConcat(): AstNode {
    let n = this.parseAdd();
    while (this.matchOp(['&'])) n = { type: 'binop', op: '&', left: n, right: this.parseAdd() };
    return n;
  }
  private parseAdd(): AstNode {
    let n = this.parseMod();
    while (true) {
      const op = this.matchOp(['+', '-']);
      if (!op) break;
      n = { type: 'binop', op, left: n, right: this.parseMod() };
    }
    return n;
  }
  private parseMod(): AstNode {
    let n = this.parseIdiv();
    while (this.matchOp(['mod'])) n = { type: 'binop', op: 'mod', left: n, right: this.parseIdiv() };
    return n;
  }
  private parseIdiv(): AstNode {
    let n = this.parseMul();
    while (this.matchOp(['\\'])) n = { type: 'binop', op: '\\', left: n, right: this.parseMul() };
    return n;
  }
  private parseMul(): AstNode {
    let n = this.parseUnary();
    while (true) {
      const op = this.matchOp(['*', '/']);
      if (!op) break;
      n = { type: 'binop', op, left: n, right: this.parseUnary() };
    }
    return n;
  }
  private parseUnary(): AstNode {
    const op = this.matchOp(['+', '-']);
    if (op) return { type: 'unop', op, arg: this.parseUnary() };
    return this.parsePow();
  }
  private parsePow(): AstNode {
    const n = this.parsePrimary();
    if (this.matchOp(['^'])) return { type: 'binop', op: '^', left: n, right: this.parseUnary() };
    return n;
  }
  private parsePrimary(): AstNode {
    const t = this.peek();
    if (t.kind === 'NUM' || t.kind === 'STR' || t.kind === 'DATE') { this.adv(); return { type: 'lit', value: t.value }; }
    if (t.kind === 'FIELD') { this.adv(); return { type: 'field', name: String(t.value) }; }
    if (t.kind === 'LPAREN') {
      this.adv();
      const n = this.parseXor();
      if (this.peek().kind !== 'RPAREN') throw new FormulaError("Missing closing parenthesis ')'.");
      this.adv();
      return n;
    }
    if (t.kind === 'IDENT') {
      this.adv();
      const ident = String(t.value);
      const low = ident.toLowerCase();
      if (this.peek().kind === 'LPAREN') {
        this.adv();
        const args: AstNode[] = [];
        if (this.peek().kind !== 'RPAREN') {
          while (true) {
            args.push(this.parseXor());
            if (this.peek().kind === 'COMMA') this.adv();
            else break;
          }
        }
        if (this.peek().kind !== 'RPAREN') throw new FormulaError(`Expected ')' after arguments to '${ident}'.`);
        this.adv();
        return { type: 'call', name: low, args };
      }
      if (low === 'true' || low === 'yes') return { type: 'lit', value: true };
      if (low === 'false' || low === 'no') return { type: 'lit', value: false };
      if (low === 'null' || low === 'empty' || low === 'nothing') return { type: 'lit', value: null };
      if (low === 'now' || low === 'date' || low === 'time' || low === 'timer' || low === 'rnd') {
        return { type: 'call', name: low, args: [] };
      }
      return { type: 'field', name: ident };
    }
    throw new FormulaError(`Unexpected token '${String(t.value)}' at position ${t.pos + 1}.`);
  }
}

export function validateFormulaSyntax(formula: string): string | null {
  if (!formula.trim()) return null;
  try {
    new Parser(tokenize(formula)).parse();
    return null;
  } catch (err) {
    return err instanceof Error ? err.message : String(err);
  }
}

const MONTH_NAMES = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const WEEKDAY_NAMES = ['', 'Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

function cmpValues(l: unknown, r: unknown): number {
  if (l === null && r === null) return 0;
  if (l instanceof Date || r instanceof Date) {
    const ld = parseDate(l);
    const rd = parseDate(r);
    if (ld && rd) return ld.getTime() < rd.getTime() ? -1 : ld.getTime() > rd.getTime() ? 1 : 0;
  }
  if (typeof l === 'boolean' && typeof r === 'boolean') return l === r ? 0 : l ? 1 : -1;
  if (isNumeric(l) && isNumeric(r)) {
    const ln = toNum(l);
    const rn = toNum(r);
    return ln < rn ? -1 : ln > rn ? 1 : 0;
  }
  const ls = toStr(l).toLowerCase();
  const rs = toStr(r).toLowerCase();
  return ls < rs ? -1 : ls > rs ? 1 : 0;
}

function addMonths(d: Date, months: number): Date {
  const out = new Date(d.getTime());
  const origDay = out.getDate();
  out.setDate(1);
  out.setMonth(out.getMonth() + months);
  const last = new Date(out.getFullYear(), out.getMonth() + 1, 0).getDate();
  out.setDate(Math.min(origDay, last));
  return out;
}

function formatVal(val: unknown, fmt = ''): string {
  if (val === null || val === undefined) return '';
  if (!fmt) return toStr(val);
  const fl = fmt.toLowerCase();
  if (val instanceof Date || ['short date', 'long date', 'general date'].includes(fl) || /yyyy|mm|dd|hh|nn/i.test(fmt)) {
    const d = parseDate(val);
    if (!d) return toStr(val);
    if (fl === 'short date') return fmtIsoDate(d, false);
    if (fl === 'long date') return `${MONTH_NAMES[d.getMonth() + 1]} ${d.getDate()}, ${d.getFullYear()}`;
    if (fl === 'general date') return fmtIsoDate(d, true);
    const pad = (n: number) => String(n).padStart(2, '0');
    return fmt
      .replace(/yyyy/gi, String(d.getFullYear()))
      .replace(/yy/gi, String(d.getFullYear()).slice(-2))
      .replace(/mmmm/gi, MONTH_NAMES[d.getMonth() + 1])
      .replace(/mmm/gi, MONTH_NAMES[d.getMonth() + 1].slice(0, 3))
      .replace(/mm/g, pad(d.getMonth() + 1))
      .replace(/dddd/gi, WEEKDAY_NAMES[d.getDay() + 1])
      .replace(/ddd/gi, WEEKDAY_NAMES[d.getDay() + 1].slice(0, 3))
      .replace(/dd/gi, pad(d.getDate()))
      .replace(/hh/gi, pad(d.getHours()))
      .replace(/nn/gi, pad(d.getMinutes()))
      .replace(/ss/gi, pad(d.getSeconds()));
  }
  const num = toNum(val, 0);
  if (fl === 'percent' || fl.endsWith('%')) {
    const dec = fl.includes('.') ? fl.split('.')[1].replace(/%/g, '').length : 2;
    return `${(num * 100).toFixed(dec)}%`;
  }
  if (fl === 'currency' || fl.startsWith('$')) {
    const dec = fl.includes('.') ? fl.split('.')[1].length : 2;
    return `$${num.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec })}`;
  }
  if (fl === 'standard') return num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (fl === 'fixed') return num.toFixed(2);
  if (fmt.includes('.')) {
    const dec = fmt.split('.')[1].replace(/#/g, '0').length;
    return fmt.includes(',') ? num.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }) : num.toFixed(dec);
  }
  if (fl === '0' || fl === '#') return String(Math.round(num));
  return toStr(val);
}

function resolveField(
  rawName: string,
  task: TaskItem,
  project: ProjectData,
  cfMap: Map<string, CustomFieldDef>,
  visiting: Set<string>,
  ctx?: CustomFieldEvalContext,
): unknown {
  const key = rawName.trim().toLowerCase();
  const hpd = Math.max(0.5, ctx?.hoursPerDay ?? 8);
  const mpd = Math.max(1, hpd * 60);
  const wds = ctx?.workingWeekdays?.length ? ctx.workingWeekdays : [1, 2, 3, 4, 5];
  const dayDate = (offset: number): Date =>
    addWorkingDaysToDate(project.startDate, offset, project.holidays ?? [], wds);

  const custom = cfMap.get(key);
  if (custom) {
    if (visiting.has(custom.fieldId)) throw new FormulaError(`Circular custom field reference involving '${custom.name}'.`);
    if (!custom.formula.trim()) return null;
    const nextVisit = new Set(visiting);
    nextVisit.add(custom.fieldId);
    return evaluateCustomField(custom, task, project, nextVisit, ctx);
  }

  const durMins = (task.milestone ? 0 : task.durationDays) * mpd;

  switch (key) {
    case 'id':
    case 'uid':
    case 'unique id':
      return task.id;
    case 'wbs':
      return task.wbs;
    case 'name':
    case 'task name':
      return task.name;
    case 'duration':
    case 'duration minutes':
      return durMins;
    case 'duration days':
      return task.milestone ? 0 : task.durationDays;
    case 'baseline duration': {
      if (task.baselineStartDay !== undefined && task.baselineFinishDay !== undefined) {
        return Math.max(0, (task.baselineFinishDay - task.baselineStartDay) * mpd);
      }
      return null;
    }
    case 'start':
    case 'early start':
      return dayDate(task.earlyStartDay);
    case 'finish':
    case 'early finish':
      return dayDate(task.earlyFinishDay);
    case 'late start':
      return dayDate(task.lateStartDay);
    case 'late finish':
      return dayDate(task.lateFinishDay);
    case 'baseline start':
      return task.baselineStartDay !== undefined ? dayDate(task.baselineStartDay) : null;
    case 'baseline finish':
      return task.baselineFinishDay !== undefined ? dayDate(task.baselineFinishDay) : null;
    case 'actual start':
      return task.percentComplete > 0 ? dayDate(task.earlyStartDay) : null;
    case 'actual finish':
      return task.percentComplete >= 100 ? dayDate(task.earlyFinishDay) : null;
    case 'deadline':
      return parseDate(task.deadline);
    case 'constraint':
    case 'constraint type':
      return task.constraintType;
    case 'constraint date':
      return parseDate(task.constraintDate);
    case 'slack':
    case 'total slack':
      return task.totalSlackDays * mpd;
    case 'free slack':
      return task.totalSlackDays * mpd;
    case '% complete':
    case 'percent complete':
      return task.percentComplete;
    case 'predecessors':
      return task.dependencies.map((d) => `${d.predecessorId}${d.linkType}`).join(', ');
    case 'priority':
      return task.priority;
    case 'resources':
    case 'resource names':
      return project.assignments
        .filter((a) => a.taskId === task.id)
        .map((a) => {
          const r = project.resources.find((res) => res.id === a.resourceId);
          if (!r) return '';
          const pct = Math.round(a.units * 100);
          return pct !== 100 ? `${r.name} (${pct}%)` : r.name;
        })
        .filter(Boolean)
        .join(', ');
    case 'work':
      return (task.workHours ?? 0) * 60;
    case 'actual work':
      return Math.round((task.workHours ?? 0) * 60 * (task.percentComplete / 100) * 100) / 100;
    case 'remaining work':
      return Math.round((task.workHours ?? 0) * 60 * (1 - task.percentComplete / 100) * 100) / 100;
    case 'fixed cost':
      return 0;
    case 'cost': {
      let labor = 0;
      for (const a of project.assignments.filter((as) => as.taskId === task.id)) {
        const r = project.resources.find((res) => res.id === a.resourceId);
        if (r) labor += (durMins / 60) * a.units * r.standardRate;
      }
      return Math.round(labor * 100) / 100;
    }
    case 'notes':
      return task.notes ?? '';
    case 'outline level':
      return task.outlineLevel;
    case 'summary':
      return task.summary;
    case 'milestone':
      return task.milestone;
    case 'critical':
      return task.critical;
    case 'missed deadline':
      return task.missedDeadline;
    case 'leveling delay':
      return (task.levelingDelayDays ?? 0) * mpd;
    case 'schedule mode':
      return task.scheduleMode;
    case 'effort driven':
      return false;
    case 'project':
    case 'project name':
    case 'title':
      return project.title;
    case 'project start':
      return parseDate(project.startDate);
    case 'project finish': {
      const maxFinish = project.tasks.length
        ? Math.max(...project.tasks.map((t) => t.earlyFinishDay))
        : 0;
      return dayDate(maxFinish);
    }
    case 'status date':
      return dayDate(project.statusDateDay ?? 0);
    case 'hours per day':
      return hpd;
    case 'minutes per day':
      return mpd;
    default:
      throw new FormulaError(`Unknown field '[${rawName}]'.`);
  }
}

function evalNode(
  node: AstNode,
  task: TaskItem,
  project: ProjectData,
  cfMap: Map<string, CustomFieldDef>,
  visiting: Set<string>,
  ctx?: CustomFieldEvalContext,
): unknown {
  const hpd = Math.max(0.5, ctx?.hoursPerDay ?? 8);
  const dpw = Math.max(1, ctx?.daysPerWeek ?? 5);

  if (node.type === 'lit') return node.value;
  if (node.type === 'field') return resolveField(node.name, task, project, cfMap, visiting, ctx);
  if (node.type === 'unop') {
    const v = evalNode(node.arg, task, project, cfMap, visiting, ctx);
    if (node.op === '+') return toNum(v);
    if (node.op === '-') return -toNum(v);
    return !toBool(v);
  }
  if (node.type === 'binop') {
    if (node.op === 'and') return toBool(evalNode(node.left, task, project, cfMap, visiting, ctx)) && toBool(evalNode(node.right, task, project, cfMap, visiting, ctx));
    if (node.op === 'or') return toBool(evalNode(node.left, task, project, cfMap, visiting, ctx)) || toBool(evalNode(node.right, task, project, cfMap, visiting, ctx));
    if (node.op === 'xor') return toBool(evalNode(node.left, task, project, cfMap, visiting, ctx)) !== toBool(evalNode(node.right, task, project, cfMap, visiting, ctx));
    const lv = evalNode(node.left, task, project, cfMap, visiting, ctx);
    const rv = evalNode(node.right, task, project, cfMap, visiting, ctx);
    switch (node.op) {
      case '&': return toStr(lv) + toStr(rv);
      case '+':
        if (lv instanceof Date && !(rv instanceof Date)) return new Date(lv.getTime() + toNum(rv) * 86400000);
        if (typeof lv === 'string' && typeof rv === 'string' && !(isNumeric(lv) && isNumeric(rv))) return lv + rv;
        return toNum(lv) + toNum(rv);
      case '-':
        if (lv instanceof Date && rv instanceof Date) return (lv.getTime() - rv.getTime()) / 86400000;
        if (lv instanceof Date) return new Date(lv.getTime() - toNum(rv) * 86400000);
        return toNum(lv) - toNum(rv);
      case '*': return toNum(lv) * toNum(rv);
      case '/': { const d = toNum(rv); if (d === 0) throw new FormulaError('Division by zero.'); return toNum(lv) / d; }
      case '\\': { const d = Math.round(toNum(rv)); if (d === 0) throw new FormulaError('Integer division by zero.'); return Math.trunc(Math.round(toNum(lv)) / d); }
      case 'mod': { const d = toNum(rv); if (d === 0) throw new FormulaError('Modulo by zero.'); return toNum(lv) % d; }
      case '^': return Math.pow(toNum(lv), toNum(rv));
      default: {
        const c = cmpValues(lv, rv);
        if (node.op === '=') return c === 0;
        if (node.op === '<>' || node.op === '!=') return c !== 0;
        if (node.op === '<') return c < 0;
        if (node.op === '<=') return c <= 0;
        if (node.op === '>') return c > 0;
        return c >= 0;
      }
    }
  }

  const fn = node.name;
  const ev = (a: AstNode) => evalNode(a, task, project, cfMap, visiting, ctx);

  // Short-circuit conditional functions
  if (fn === 'iif') {
    if (node.args.length !== 3) throw new FormulaError('IIf() expects 3 arguments.');
    return toBool(ev(node.args[0])) ? ev(node.args[1]) : ev(node.args[2]);
  }
  if (fn === 'switch') {
    if (node.args.length < 2 || node.args.length % 2 !== 0) throw new FormulaError('Switch() expects pairs of arguments.');
    for (let i = 0; i < node.args.length; i += 2) {
      if (toBool(ev(node.args[i]))) return ev(node.args[i + 1]);
    }
    return null;
  }
  if (fn === 'choose') {
    if (node.args.length < 2) throw new FormulaError('Choose() expects an index and choices.');
    const idx = Math.round(toNum(ev(node.args[0])));
    return idx >= 1 && idx < node.args.length ? ev(node.args[idx]) : null;
  }
  if (fn === 'nz') {
    const v = node.args.length ? ev(node.args[0]) : null;
    if (v === null || v === undefined || v === '') return node.args.length > 1 ? ev(node.args[1]) : '';
    return v;
  }

  const args = node.args.map(ev);
  const need = (n: number) => { if (args.length < n) throw new FormulaError(`${fn}() expects at least ${n} argument(s).`); };

  switch (fn) {
    // Conversion
    case 'asc': { need(1); const s = toStr(args[0]); return s ? s.charCodeAt(0) : 0; }
    case 'chr': need(1); return String.fromCharCode(Math.max(0, Math.round(toNum(args[0]))));
    case 'cbool': need(1); return toBool(args[0]);
    case 'cbyte': need(1); return Math.max(0, Math.min(255, Math.round(toNum(args[0]))));
    case 'ccur': need(1); return Math.round(toNum(args[0]) * 10000) / 10000;
    case 'cdbl': case 'cdec': case 'csng': case 'cvar': need(1); return toNum(args[0]);
    case 'cint': case 'clng': need(1); return Math.round(toNum(args[0]));
    case 'cdate': need(1); return parseDate(args[0]);
    case 'cstr': case 'str': need(1); return toStr(args[0]);
    case 'val': { need(1); const m = /^\s*([+-]?\d+(?:\.\d+)?)/.exec(toStr(args[0])); return m ? Number(m[1]) : 0; }
    case 'hex': need(1); return Math.round(toNum(args[0])).toString(16).toUpperCase();
    case 'oct': need(1); return Math.round(toNum(args[0])).toString(8);
    case 'isdate': need(1); return parseDate(args[0]) !== null;
    case 'isnull': need(1); return args[0] === null || args[0] === undefined;
    case 'isempty': need(1); return args[0] === null || args[0] === undefined || args[0] === '';
    case 'isnumeric': need(1); return isNumeric(args[0]);
    case 'iserror': return false;

    // Project & Date/Time
    case 'projdatediff': {
      need(2);
      const d1 = parseDate(args[0]);
      const d2 = parseDate(args[1]);
      return d1 && d2 ? workingMinutesBetween(d1, d2, hpd) : 0;
    }
    case 'projdateadd': {
      need(2);
      const d = parseDate(args[0]);
      return d ? addWorkingMinutes(d, parseDurationMinutes(args[1], hpd, dpw), hpd) : null;
    }
    case 'projdatesub': {
      need(2);
      const d = parseDate(args[0]);
      return d ? addWorkingMinutes(d, -parseDurationMinutes(args[1], hpd, dpw), hpd) : null;
    }
    case 'projdateconv': { need(1); const d = parseDate(args[0]); return d ? fmtIsoDate(d, false) : ''; }
    case 'projdurvalue': need(1); return parseDurationMinutes(args[0], hpd, dpw);
    case 'projdurconv': {
      need(2);
      const mins = parseDurationMinutes(args[0], hpd, dpw);
      const u = toStr(args[1]).trim().toLowerCase();
      const mpd = Math.max(1, hpd * 60);
      if (['m', 'min', 'minutes', '3', '4', '35'].includes(u)) return `${mins}m`;
      if (['h', 'hr', 'hours', '5', '6', '37'].includes(u)) return `${mins / 60}h`;
      if (['w', 'wk', 'weeks', '9', '10', '41'].includes(u)) return `${mins / (mpd * dpw)}w`;
      return `${mins / mpd}d`;
    }
    case 'dateadd': {
      need(3);
      const d = parseDate(args[2]);
      if (!d) return null;
      const iv = toStr(args[0]).trim().toLowerCase();
      const num = toNum(args[1]);
      if (iv === 'yyyy') return addMonths(d, Math.round(num) * 12);
      if (iv === 'q') return addMonths(d, Math.round(num) * 3);
      if (iv === 'm') return addMonths(d, Math.round(num));
      if (iv === 'd' || iv === 'y' || iv === 'w') return new Date(d.getTime() + Math.round(num) * 86400000);
      if (iv === 'ww') return new Date(d.getTime() + Math.round(num) * 7 * 86400000);
      if (iv === 'h') return new Date(d.getTime() + num * 3600000);
      if (iv === 'n') return new Date(d.getTime() + num * 60000);
      if (iv === 's') return new Date(d.getTime() + num * 1000);
      throw new FormulaError(`Unsupported DateAdd interval '${iv}'.`);
    }
    case 'datediff': {
      need(3);
      const d1 = parseDate(args[1]);
      const d2 = parseDate(args[2]);
      if (!d1 || !d2) return 0;
      const iv = toStr(args[0]).trim().toLowerCase();
      const diffMs = d2.getTime() - d1.getTime();
      if (iv === 'yyyy') return d2.getFullYear() - d1.getFullYear();
      if (iv === 'q') return (d2.getFullYear() - d1.getFullYear()) * 4 + (Math.floor(d2.getMonth() / 3) - Math.floor(d1.getMonth() / 3));
      if (iv === 'm') return (d2.getFullYear() - d1.getFullYear()) * 12 + (d2.getMonth() - d1.getMonth());
      if (iv === 'd' || iv === 'y') return Math.round(diffMs / 86400000);
      if (iv === 'w' || iv === 'ww') return Math.trunc(diffMs / (7 * 86400000));
      if (iv === 'h') return diffMs / 3600000;
      if (iv === 'n') return diffMs / 60000;
      if (iv === 's') return diffMs / 1000;
      throw new FormulaError(`Unsupported DateDiff interval '${iv}'.`);
    }
    case 'datepart': {
      need(2);
      const d = parseDate(args[1]);
      if (!d) return 0;
      const iv = toStr(args[0]).trim().toLowerCase();
      if (iv === 'yyyy') return d.getFullYear();
      if (iv === 'q') return Math.floor(d.getMonth() / 3) + 1;
      if (iv === 'm') return d.getMonth() + 1;
      if (iv === 'd') return d.getDate();
      if (iv === 'w') return d.getDay() + 1;
      if (iv === 'y') return Math.floor((d.getTime() - new Date(d.getFullYear(), 0, 0).getTime()) / 86400000);
      if (iv === 'ww') return Math.ceil((Math.floor((d.getTime() - new Date(d.getFullYear(), 0, 1).getTime()) / 86400000) + new Date(d.getFullYear(), 0, 1).getDay() + 1) / 7);
      if (iv === 'h') return d.getHours();
      if (iv === 'n') return d.getMinutes();
      if (iv === 's') return d.getSeconds();
      throw new FormulaError(`Unsupported DatePart interval '${iv}'.`);
    }
    case 'dateserial': need(3); return new Date(Math.round(toNum(args[0])), Math.round(toNum(args[1])) - 1, Math.round(toNum(args[2])));
    case 'datevalue': { need(1); const d = parseDate(args[0]); return d ? new Date(d.getFullYear(), d.getMonth(), d.getDate()) : null; }
    case 'timeserial': need(3); return new Date(1900, 0, 1, Math.round(toNum(args[0])) % 24, Math.round(toNum(args[1])) % 60, Math.round(toNum(args[2])) % 60);
    case 'timevalue': { need(1); const d = parseDate(args[0]); return d ? d.toTimeString().slice(0, 8) : '00:00:00'; }
    case 'year': { need(1); const d = parseDate(args[0]); return d ? d.getFullYear() : 0; }
    case 'month': { need(1); const d = parseDate(args[0]); return d ? d.getMonth() + 1 : 0; }
    case 'day': { need(1); const d = parseDate(args[0]); return d ? d.getDate() : 0; }
    case 'hour': { need(1); const d = parseDate(args[0]); return d ? d.getHours() : 0; }
    case 'minute': { need(1); const d = parseDate(args[0]); return d ? d.getMinutes() : 0; }
    case 'second': { need(1); const d = parseDate(args[0]); return d ? d.getSeconds() : 0; }
    case 'weekday': {
      need(1);
      const d = parseDate(args[0]);
      if (!d) return 0;
      const first = args.length > 1 ? Math.round(toNum(args[1])) : 1;
      const sun1 = d.getDay() + 1;
      return ((sun1 - first + 7) % 7) + 1;
    }
    case 'weekdayname': {
      need(1);
      const idx = Math.round(toNum(args[0]));
      const ab = args.length > 1 ? toBool(args[1]) : false;
      return idx >= 1 && idx <= 7 ? (ab ? WEEKDAY_NAMES[idx].slice(0, 3) : WEEKDAY_NAMES[idx]) : '';
    }
    case 'monthname': {
      need(1);
      const idx = Math.round(toNum(args[0]));
      const ab = args.length > 1 ? toBool(args[1]) : false;
      return idx >= 1 && idx <= 12 ? (ab ? MONTH_NAMES[idx].slice(0, 3) : MONTH_NAMES[idx]) : '';
    }
    case 'date': { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); }
    case 'now': return new Date();
    case 'time': return new Date().toTimeString().slice(0, 8);
    case 'timer': { const n = new Date(); return n.getHours() * 3600 + n.getMinutes() * 60 + n.getSeconds(); }

    // Math
    case 'abs': need(1); return Math.abs(toNum(args[0]));
    case 'atn': need(1); return Math.atan(toNum(args[0]));
    case 'cos': need(1); return Math.cos(toNum(args[0]));
    case 'sin': need(1); return Math.sin(toNum(args[0]));
    case 'tan': need(1); return Math.tan(toNum(args[0]));
    case 'exp': need(1); return Math.exp(toNum(args[0]));
    case 'fix': need(1); return Math.trunc(toNum(args[0]));
    case 'int': need(1); return Math.floor(toNum(args[0]));
    case 'log': { need(1); const v = toNum(args[0]); if (v <= 0) throw new FormulaError('Log() requires a positive number.'); return Math.log(v); }
    case 'rnd': return Math.random();
    case 'round': { need(1); const dec = args.length > 1 ? Math.round(toNum(args[1])) : 0; const f = 10 ** dec; return Math.round(toNum(args[0]) * f) / f; }
    case 'sgn': { need(1); const v = toNum(args[0]); return v > 0 ? 1 : v < 0 ? -1 : 0; }
    case 'sqr': { need(1); const v = toNum(args[0]); if (v < 0) throw new FormulaError('Sqr() requires a non-negative number.'); return Math.sqrt(v); }
    case 'min': return args.length ? Math.min(...args.map((a) => toNum(a))) : 0;
    case 'max': return args.length ? Math.max(...args.map((a) => toNum(a))) : 0;

    // Text
    case 'len': need(1); return toStr(args[0]).length;
    case 'mid': {
      need(2);
      const s = toStr(args[0]);
      const start = Math.max(1, Math.round(toNum(args[1]))) - 1;
      return args.length >= 3 ? s.slice(start, start + Math.max(0, Math.round(toNum(args[2])))) : s.slice(start);
    }
    case 'left': need(2); return toStr(args[0]).slice(0, Math.max(0, Math.round(toNum(args[1]))));
    case 'right': { need(2); const s = toStr(args[0]); const n = Math.max(0, Math.round(toNum(args[1]))); return n > 0 ? s.slice(-n) : ''; }
    case 'trim': need(1); return toStr(args[0]).trim();
    case 'ltrim': need(1); return toStr(args[0]).trimStart();
    case 'rtrim': need(1); return toStr(args[0]).trimEnd();
    case 'ucase': need(1); return toStr(args[0]).toUpperCase();
    case 'lcase': need(1); return toStr(args[0]).toLowerCase();
    case 'instr': {
      need(2);
      let start = 0;
      let hay = '';
      let needle = '';
      let cmp = 1;
      if (typeof args[0] === 'number' && args.length >= 3) {
        start = Math.max(1, Math.round(args[0])) - 1;
        hay = toStr(args[1]);
        needle = toStr(args[2]);
        cmp = args.length >= 4 ? Math.round(toNum(args[3])) : 1;
      } else {
        hay = toStr(args[0]);
        needle = toStr(args[1]);
        cmp = args.length >= 3 ? Math.round(toNum(args[2])) : 1;
      }
      const idx = cmp === 1 ? hay.toLowerCase().indexOf(needle.toLowerCase(), start) : hay.indexOf(needle, start);
      return idx >= 0 ? idx + 1 : 0;
    }
    case 'instrrev': {
      need(2);
      const hay = toStr(args[0]);
      const needle = toStr(args[1]);
      const start = args.length >= 3 && toNum(args[2]) > 0 ? Math.round(toNum(args[2])) : hay.length;
      const idx = hay.toLowerCase().slice(0, start).lastIndexOf(needle.toLowerCase());
      return idx >= 0 ? idx + 1 : 0;
    }
    case 'replace': {
      need(3);
      const s = toStr(args[0]);
      const find = toStr(args[1]);
      const repl = toStr(args[2]);
      if (!find) return s;
      const start = args.length >= 4 ? Math.max(1, Math.round(toNum(args[3]))) - 1 : 0;
      const count = args.length >= 5 ? Math.round(toNum(args[4])) : -1;
      const target = s.slice(start);
      if (count < 0) return target.split(find).join(repl);
      let out = target;
      for (let i = 0; i < count; i += 1) out = out.replace(find, repl);
      return out;
    }
    case 'strcomp': {
      need(2);
      let s1 = toStr(args[0]);
      let s2 = toStr(args[1]);
      if ((args.length >= 3 ? Math.round(toNum(args[2])) : 0) === 1) {
        s1 = s1.toLowerCase();
        s2 = s2.toLowerCase();
      }
      return s1 < s2 ? -1 : s1 > s2 ? 1 : 0;
    }
    case 'strconv': {
      need(2);
      const s = toStr(args[0]);
      const c = Math.round(toNum(args[1]));
      if (c === 1) return s.toUpperCase();
      if (c === 2) return s.toLowerCase();
      if (c === 3) return s.replace(/\b\w/g, (m) => m.toUpperCase());
      return s;
    }
    case 'strreverse': need(1); return toStr(args[0]).split('').reverse().join('');
    case 'space': need(1); return ' '.repeat(Math.max(0, Math.round(toNum(args[0]))));
    case 'string': {
      need(2);
      const n = Math.max(0, Math.round(toNum(args[0])));
      const ch = typeof args[1] === 'number' ? String.fromCharCode(Math.round(args[1])) : (toStr(args[1])[0] || ' ');
      return ch.repeat(n);
    }
    case 'format': need(1); return formatVal(args[0], args.length > 1 ? toStr(args[1]) : '');
    default:
      throw new FormulaError(`Unknown function '${fn}'.`);
  }
}

export function evaluateCustomField(
  cf: CustomFieldDef,
  task: TaskItem,
  project: ProjectData,
  visiting?: Set<string>,
  ctx?: CustomFieldEvalContext,
): unknown {
  if (!cf.formula.trim()) return null;
  const cfMap = new Map<string, CustomFieldDef>();
  for (const c of project.customFields ?? []) {
    cfMap.set(c.name.trim().toLowerCase(), c);
  }
  const ast = new Parser(tokenize(cf.formula)).parse();
  const seen = visiting ? new Set(visiting) : new Set<string>([cf.fieldId]);
  return evalNode(ast, task, project, cfMap, seen, ctx);
}

export function formatCustomFieldValue(
  cf: CustomFieldDef,
  raw: unknown,
  durationUnit: DurationUnit = 'days',
  hoursPerDay = 8,
  daysPerWeek = 5,
): string {
  if (raw === null || raw === undefined || raw === '') {
    return cf.fieldType === 'flag' ? 'No' : '';
  }
  if (cf.fieldType === 'flag') return toBool(raw) ? 'Yes' : 'No';
  if (cf.fieldType === 'date') {
    const d = parseDate(raw);
    return d ? fmtIsoDate(d, false) : toStr(raw);
  }
  if (cf.fieldType === 'duration') {
    const mins = parseDurationMinutes(raw, hoursPerDay, daysPerWeek);
    const hpd = Math.max(0.5, hoursPerDay);
    if (durationUnit === 'minutes') return `${mins}m`;
    if (durationUnit === 'hours') return `${(mins / 60).toFixed(1).replace(/\.0$/, '')}h`;
    if (durationUnit === 'weeks') return `${(mins / (hpd * 60 * Math.max(1, daysPerWeek))).toFixed(2).replace(/\.?0+$/, '')}w`;
    return `${(mins / (hpd * 60)).toFixed(2).replace(/\.?0+$/, '')}d`;
  }
  if (cf.fieldType === 'number') {
    const n = toNum(raw);
    return Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/\.?0+$/, '');
  }
  return toStr(raw);
}

function getDescendantLeafTasks(summaryTask: TaskItem, project: ProjectData): TaskItem[] {
  const idx = project.tasks.findIndex((t) => t.id === summaryTask.id);
  if (idx < 0) return [];
  const baseLevel = summaryTask.outlineLevel ?? 0;
  const out: TaskItem[] = [];
  for (let i = idx + 1; i < project.tasks.length; i += 1) {
    const tk = project.tasks[i];
    if ((tk.outlineLevel ?? 0) <= baseLevel) break;
    if (!tk.summary) out.push(tk);
  }
  return out;
}

export function evaluateSummaryRollup(
  cf: CustomFieldDef,
  subtasks: TaskItem[],
  project: ProjectData,
  durationUnit: DurationUnit = 'days',
  hoursPerDay = 8,
  daysPerWeek = 5,
  workingWeekdays?: number[],
): string {
  const action: SummaryRowAction = cf.summaryAction ?? 'none';
  if (action === 'none') return '';
  if (!cf.formula.trim() && action !== 'count') return '';
  if (subtasks.length === 0) return action === 'count' ? '0' : '';

  const ctx: CustomFieldEvalContext = { hoursPerDay, daysPerWeek, workingWeekdays };
  const rawVals: unknown[] = [];
  for (const st of subtasks) {
    if (!cf.formula.trim()) continue;
    try {
      const val = evaluateCustomField(cf, st, project, undefined, ctx);
      if (val !== null && val !== undefined && val !== '') {
        rawVals.push(val);
      }
    } catch {
      return '#ERR';
    }
  }

  if (action === 'count') {
    return String(cf.formula.trim() ? rawVals.length : subtasks.length);
  }
  if (rawVals.length === 0) return '';

  if (action === 'any_yes') return rawVals.some((v) => toBool(v)) ? 'Yes' : 'No';
  if (action === 'all_yes') return rawVals.every((v) => toBool(v)) ? 'Yes' : 'No';

  if (cf.fieldType === 'date') {
    const dates = rawVals.map((v) => parseDate(v)).filter((d): d is Date => d !== null);
    if (dates.length === 0) return '';
    if (action === 'min') {
      const m = dates.reduce((a, b) => (a.getTime() <= b.getTime() ? a : b));
      return formatCustomFieldValue(cf, m, durationUnit, hoursPerDay, daysPerWeek);
    }
    if (action === 'max') {
      const m = dates.reduce((a, b) => (a.getTime() >= b.getTime() ? a : b));
      return formatCustomFieldValue(cf, m, durationUnit, hoursPerDay, daysPerWeek);
    }
    if (action === 'average') {
      const avg = dates.reduce((acc, d) => acc + d.getTime(), 0) / dates.length;
      return formatCustomFieldValue(cf, new Date(avg), durationUnit, hoursPerDay, daysPerWeek);
    }
    return '';
  }

  if (cf.fieldType === 'duration') {
    const mins = rawVals.map((v) => parseDurationMinutes(v, hoursPerDay, daysPerWeek));
    if (mins.length === 0) return '';
    let res: number;
    if (action === 'sum') res = mins.reduce((a, b) => a + b, 0);
    else if (action === 'average') res = mins.reduce((a, b) => a + b, 0) / mins.length;
    else if (action === 'min') res = Math.min(...mins);
    else if (action === 'max') res = Math.max(...mins);
    else return '';
    return formatCustomFieldValue(cf, res, durationUnit, hoursPerDay, daysPerWeek);
  }

  const nums: number[] = [];
  for (const v of rawVals) {
    if (typeof v === 'boolean') nums.push(v ? 1 : 0);
    else if (isNumeric(v)) nums.push(toNum(v));
  }
  const fmtNum = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/\.?0+$/, ''));

  if (action === 'sum' || action === 'average') {
    if (nums.length === 0) return '';
    const res = action === 'sum'
      ? nums.reduce((a, b) => a + b, 0)
      : nums.reduce((a, b) => a + b, 0) / nums.length;
    return cf.fieldType === 'number'
      ? formatCustomFieldValue(cf, res, durationUnit, hoursPerDay, daysPerWeek)
      : fmtNum(res);
  }

  if (action === 'min' || action === 'max') {
    if (nums.length > 0 && nums.length === rawVals.length) {
      const res = action === 'min' ? Math.min(...nums) : Math.max(...nums);
      return cf.fieldType === 'number'
        ? formatCustomFieldValue(cf, res, durationUnit, hoursPerDay, daysPerWeek)
        : fmtNum(res);
    }
    const strs = rawVals.map((v) => toStr(v)).sort();
    return action === 'min' ? strs[0] : strs[strs.length - 1];
  }

  return '';
}

export function evaluateAndFormatCustomField(
  cf: CustomFieldDef,
  task: TaskItem,
  project: ProjectData,
  durationUnit: DurationUnit = 'days',
  hoursPerDay = 8,
  daysPerWeek = 5,
  workingWeekdays?: number[],
): string {
  if (task.summary) {
    const action: SummaryRowAction = cf.summaryAction ?? 'none';
    if (action === 'none') return '';
    if (action !== 'formula') {
      return evaluateSummaryRollup(
        cf,
        getDescendantLeafTasks(task, project),
        project,
        durationUnit,
        hoursPerDay,
        daysPerWeek,
        workingWeekdays,
      );
    }
  }
  if (!cf.formula.trim()) return cf.fieldType === 'flag' ? 'No' : '';
  try {
    const raw = evaluateCustomField(cf, task, project, undefined, { hoursPerDay, daysPerWeek, workingWeekdays });
    return formatCustomFieldValue(cf, raw, durationUnit, hoursPerDay, daysPerWeek);
  } catch {
    return '#ERR';
  }
}
