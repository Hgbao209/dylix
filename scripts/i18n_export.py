#!/usr/bin/env python3
"""Export unwrapped Chinese UI strings for Vietnamese translation, then apply filled translations.

Usage:
  python3 scripts/i18n_export.py                    # write i18n/pending_vi.json
  python3 scripts/i18n_export.py --apply FILE       # wrap keys with DXLoc and update vi.lproj
  python3 scripts/i18n_export.py --self-test        # internal checks
"""
import argparse
import json
import os
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CJK = re.compile(r'[\u4e00-\u9fff]')
LITERAL = re.compile(r'@"((?:[^"\\]|\\.)*)"')
WRAPPED = re.compile(r'(?:DXLoc|DXLocVal|DXLocFmt|NSLocalizedString)\(\s*$')
NON_UI = re.compile(
    r'(?:isEqual(?:ToString)?|hasPrefix|hasSuffix|containsString|rangeOfString|'
    r'objectForKey(?:edSubscript)?|valueForKey|setObject|setValue|removeObjectForKey)\s*:\s*$'
)
FORMAT = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d+)?(?:ll|[hq])?[@dDiIfFuUlLeEgGxXoOcsp]')
SOURCE_GLOBS = ('App/**/*.m', 'App/**/*.h', 'ShareExtension/*.m', 'ShareExtension/*.h')
SKIP_FILES = {'App/DylixI18n.m', 'App/AI/Core/TFAIDeveloperPrompt.h'}
MAX_OCCURRENCES = 20


def decode(raw):
    escapes = {'n': '\n', 'r': '\r', 't': '\t', '"': '"', "'": "'", '\\': '\\'}
    return re.sub(r'\\(.)', lambda m: escapes.get(m.group(1), m.group(1)), raw)


def encode(text):
    return (text.replace('\\', '\\\\').replace('"', '\\"')
                .replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t'))


def mask_comments(src):
    """Blank comments without changing offsets, so regex spans stay usable."""
    out = list(src)
    i = 0
    n = len(src)
    while i < n:
        if src.startswith('//', i):
            while i < n and src[i] != '\n':
                out[i] = ' '
                i += 1
        elif src.startswith('/*', i):
            while i < n and not src.startswith('*/', i):
                if src[i] != '\n':
                    out[i] = ' '
                i += 1
            if i < n:
                out[i] = out[i + 1] = ' '
                i += 2
        elif src[i] == '"':
            i += 1
            while i < n:
                if src[i] == '\\':
                    i += 2
                elif src[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
        else:
            i += 1
    return ''.join(out)


def source_files(root):
    for pattern in SOURCE_GLOBS:
        for path in sorted(root.glob(pattern)):
            rel = path.relative_to(root).as_posix()
            if rel not in SKIP_FILES and path.is_file():
                yield path


def load_strings(path):
    result = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding='utf-8').splitlines():
        match = re.match(r'\s*"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;', line)
        if match:
            result.setdefault(decode(match.group(1)), decode(match.group(2)))
    return result


def line_number(text, pos):
    return text.count('\n', 0, pos) + 1


def is_preprocessor(text, pos):
    line_start = text.rfind('\n', 0, pos) + 1
    return text[line_start:pos].lstrip().startswith('#')


def skippable(text, pos):
    before = text[:pos]
    return bool(WRAPPED.search(before) or NON_UI.search(before) or is_preprocessor(text, pos))


def scan(root):
    translations = load_strings(root / 'Resources/vi.lproj/Localizable.strings')
    entries = {}
    for path in source_files(root):
        src = path.read_text(encoding='utf-8', errors='replace')
        masked = mask_comments(src)
        rel = path.relative_to(root).as_posix()
        for match in LITERAL.finditer(masked):
            key = decode(match.group(1))
            if not CJK.search(key) or skippable(masked, match.start()):
                continue
            entry = entries.setdefault(key, {
                'key': key,
                'suggested': translations.get(key, ''),
                'translation': '',
                'count': 0,
                'occurrences': [],
            })
            entry['count'] += 1
            if len(entry['occurrences']) < MAX_OCCURRENCES:
                entry['occurrences'].append(f'{rel}:{line_number(masked, match.start())}')
    return [entries[key] for key in sorted(entries)]


def formats(text):
    return [m.group(0) for m in FORMAT.finditer(text)]


def apply(root, path):
    data = json.loads(path.read_text(encoding='utf-8'))
    raw = data['entries'] if isinstance(data, dict) and 'entries' in data else data
    translations = {}
    skipped = []
    for item in raw:
        key = item.get('key', '')
        value = item.get('translation', '')
        if not value or not CJK.search(key):
            continue
        if formats(key) != formats(value):
            skipped.append(key)
            continue
        translations[key] = value

    wrapped = 0
    source_keys = set()
    for source in source_files(root):
        src = source.read_text(encoding='utf-8', errors='replace')
        masked = mask_comments(src)
        replacements = []
        for match in LITERAL.finditer(masked):
            key = decode(match.group(1))
            if key in translations and not skippable(masked, match.start()):
                replacements.append((match.start(), match.end(), f'DXLoc(@"{encode(key)}")'))
                source_keys.add(key)
        if replacements:
            for start, end, text in reversed(replacements):
                src = src[:start] + text + src[end:]
            if 'DylixI18n.h' not in src:
                rel = os.path.relpath(root / 'App/DylixI18n.h', source.parent)
                header = f'#import "{rel}"\n'
                if src.startswith('#pragma once'):
                    first_line = src.find('\n') + 1
                    src = src[:first_line] + header + src[first_line:]
                else:
                    src = header + src
            source.write_text(src, encoding='utf-8')
            wrapped += len(replacements)

    vi_path = root / 'Resources/vi.lproj/Localizable.strings'
    existing = load_strings(vi_path)
    new = [(key, translations[key]) for key in sorted(source_keys)
           if key not in existing and key in translations]
    if new:
        with vi_path.open('a', encoding='utf-8') as out:
            out.write('\n/* Added by scripts/i18n_export.py */\n')
            for key, value in new:
                out.write(f'"{encode(key)}" = "{encode(value)}";\n')
    print(f'wrapped {wrapped} literal(s), added {len(new)} translation(s)')
    if skipped:
        print(f'skipped {len(skipped)} translation(s) with mismatched format specifiers', file=sys.stderr)
    return wrapped, len(new)


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / 'App').mkdir()
        (root / 'App/DylixI18n.h').write_text('// i18n\n', encoding='utf-8')
        (root / 'Resources/vi.lproj').mkdir(parents=True)
        source = root / 'App/Demo.m'
        source.write_text(
            'void f(void) {\n'
            '  id a = @"取消";\n'
            '  id b = DXLoc(@"已翻译");\n'
            '  if ([x isEqual:@"比较"]) { }\n'
            '  id c = @"%@ 秒";\n'
            '  /* @"注释" */\n'
            '}\n',
            encoding='utf-8',
        )
        (root / 'Resources/vi.lproj/Localizable.strings').write_text('"已翻译" = "Translated";\n', encoding='utf-8')
        entries = scan(root)
        keys = [item['key'] for item in entries]
        assert keys == ['%@ 秒', '取消'], keys
        assert next(item for item in entries if item['key'] == '取消')['suggested'] == ''
        assert '已翻译' not in keys
        export = root / 'pending.json'
        export.write_text(json.dumps({'entries': [
            {'key': '取消', 'translation': 'Hủy'},
            {'key': '%@ 秒', 'translation': '%@ giây'},
            {'key': '比较', 'translation': 'So sánh'},
            {'key': '%@ 秒', 'translation': 'Sai %d'},
        ]}, ensure_ascii=False), encoding='utf-8')
        wrapped, added = apply(root, export)
        assert (wrapped, added) == (2, 2), (wrapped, added)
        out = source.read_text(encoding='utf-8')
        assert 'id a = DXLoc(@"取消");' in out
        assert 'id b = DXLoc(@"已翻译");' in out
        assert 'isEqual:@"比较"' in out
        assert '/* @"注释" */' in out
        assert 'id c = DXLoc(@"%@ 秒");' in out
        assert '#import "DylixI18n.h"' in out
        strings = (root / 'Resources/vi.lproj/Localizable.strings').read_text(encoding='utf-8')
        assert '"取消" = "Hủy";' in strings and '"%@ 秒" = "%@ giây";' in strings
        assert '"比较"' not in strings
    print('self-test ok')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'i18n/pending_vi.json')
    parser.add_argument('--apply', type=pathlib.Path, help='Apply a filled export file')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    root = ROOT
    if args.apply:
        apply(root, args.apply)
        return
    entries = scan(root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        'usage': 'Fill "translation"; "suggested" copies an existing vi.lproj value. '
                 'Then run: python3 scripts/i18n_export.py --apply <file>',
        'entries': entries,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'exported {len(entries)} key(s) to {args.output}')


if __name__ == '__main__':
    main()
