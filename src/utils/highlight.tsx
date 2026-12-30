import type { ReactNode } from 'react';
import type { FileLanguage } from '../types/project';

type TokenKind = 'plain' | 'comment' | 'string' | 'keyword' | 'number' | 'builtin' | 'key';

interface Token {
  kind: TokenKind;
  value: string;
}

const PY_KEYWORDS = new Set([
  'from', 'import', 'as', 'def', 'class', 'return', 'if', 'elif', 'else',
  'for', 'in', 'while', 'try', 'except', 'finally', 'with', 'raise', 'pass',
  'break', 'continue', 'and', 'or', 'not', 'is', 'None', 'True', 'False',
  'lambda', 'nonlocal', 'global', 'yield', 'assert', 'super', 'self',
]);

const BASH_KEYWORDS = new Set([
  'if', 'then', 'else', 'elif', 'fi', 'for', 'do', 'done', 'in', 'set',
  'exit', 'echo', 'cd', 'mkdir', 'cp', 'cat', 'chmod', 'command', 'exec',
  'source', 'export', 'local', 'true', 'false',
]);

const TOKEN_CLASSES: Record<TokenKind, string> = {
  plain: 'text-[#D6DEEB]',
  comment: 'text-[#6E7C91] italic',
  string: 'text-[#9AD0A8]',
  keyword: 'text-[#7DD3C8] font-medium',
  number: 'text-[#E9B872]',
  builtin: 'text-[#A5C4F7]',
  key: 'text-[#C8B6FF]',
};

function tokenizeLine(line: string, language: FileLanguage): Token[] {
  if (language === 'markdown' || language === 'text') {
    if (line.startsWith('#')) {
      return [{ kind: 'keyword', value: line }];
    }
    if (line.startsWith('```')) {
      return [{ kind: 'comment', value: line }];
    }
    return [{ kind: 'plain', value: line }];
  }

  if (language === 'desktop' || language === 'toml') {
    const trimmed = line.trimStart();
    if (trimmed.startsWith('#')) return [{ kind: 'comment', value: line }];
    if (trimmed.startsWith('[')) return [{ kind: 'keyword', value: line }];
    const eqIndex = line.indexOf('=');
    if (eqIndex > 0) {
      return [
        { kind: 'key', value: line.slice(0, eqIndex) },
        { kind: 'plain', value: '=' },
        { kind: 'string', value: line.slice(eqIndex + 1) },
      ];
    }
    return [{ kind: 'plain', value: line }];
  }

  if (language === 'qss') {
    const trimmed = line.trimStart();
    if (trimmed.startsWith('/*')) return [{ kind: 'comment', value: line }];
    if (trimmed.endsWith('{')) return [{ kind: 'keyword', value: line }];
    const colonIdx = line.indexOf(':');
    if (colonIdx > 0 && !trimmed.startsWith('Q')) {
      return [
        { kind: 'key', value: line.slice(0, colonIdx) },
        { kind: 'plain', value: ':' },
        { kind: 'string', value: line.slice(colonIdx + 1) },
      ];
    }
    return [{ kind: 'plain', value: line }];
  }

  if (language === 'svg') {
    return [{ kind: line.trimStart().startsWith('<') ? 'builtin' : 'plain', value: line }];
  }

  const keywords = language === 'bash' ? BASH_KEYWORDS : PY_KEYWORDS;
  const tokens: Token[] = [];
  let i = 0;

  while (i < line.length) {
    const ch = line[i];

    // Line comment
    if (ch === '#') {
      tokens.push({ kind: 'comment', value: line.slice(i) });
      break;
    }

    // String literal
    if (ch === '"' || ch === "'") {
      let j = i + 1;
      while (j < line.length) {
        if (line[j] === '\\') {
          j += 2;
          continue;
        }
        if (line[j] === ch) {
          j += 1;
          break;
        }
        j += 1;
      }
      tokens.push({ kind: 'string', value: line.slice(i, j) });
      i = j;
      continue;
    }

    // Number literal
    if (/[0-9]/.test(ch) && (i === 0 || !/[A-Za-z_]/.test(line[i - 1]))) {
      let j = i;
      while (j < line.length && /[0-9._]/.test(line[j])) j += 1;
      tokens.push({ kind: 'number', value: line.slice(i, j) });
      i = j;
      continue;
    }

    // Identifier / keyword
    if (/[A-Za-z_]/.test(ch)) {
      let j = i;
      while (j < line.length && /[A-Za-z0-9_]/.test(line[j])) j += 1;
      const word = line.slice(i, j);
      if (keywords.has(word)) {
        tokens.push({ kind: 'keyword', value: word });
      } else if (word.startsWith('Q') && word.length > 1 && /[A-Z]/.test(word[1])) {
        tokens.push({ kind: 'builtin', value: word });
      } else {
        tokens.push({ kind: 'plain', value: word });
      }
      i = j;
      continue;
    }

    // Punctuation/whitespace run
    let j = i + 1;
    while (j < line.length && !/[#"'0-9A-Za-z_]/.test(line[j])) j += 1;
    tokens.push({ kind: 'plain', value: line.slice(i, j) });
    i = j;
  }

  return tokens;
}

export function renderHighlightedLine(line: string, language: FileLanguage): ReactNode {
  if (!line) return '\u00A0';
  const tokens = tokenizeLine(line, language);
  return tokens.map((tok, idx) => (
    <span key={idx} className={TOKEN_CLASSES[tok.kind]}>
      {tok.value}
    </span>
  ));
}
