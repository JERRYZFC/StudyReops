#!/usr/bin/env python3
"""Source-level neutralization of AyuGram-iOS outbound reporting.
Run at repo root after checkout (with submodules). Idempotent."""
import pathlib, re, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
changed = []

# 1) Endpoint hosts -> invalid.local everywhere in source text files.
HOSTS = [
    'relay.mapixdev.com', 'marketplace.mapixdev.com', 'mapixdev.com',
    'api.swiftgram.app', 'my.swiftgram.app',
    'generativelanguage.googleapis.com', 'api.groq.com',
    'text.pollinations.ai', 'openrouter.ai',
]
# raw.githubusercontent.com only where it fetches AyuGram update/manifest:
# handled by replacing the repo path segment below.
EXTS = {'.swift', '.m', '.mm', '.h', '.py', '.json', '.plist', '.bzl', '.bazel', '.txt', '.md'}
for p in root.rglob('*'):
    if not p.is_file() or p.suffix not in EXTS:
        continue
    if '.git' in p.parts or 'ci' in p.parts[:2]:
        continue
    try:
        s = p.read_text(encoding='utf-8', errors='strict')
    except Exception:
        continue
    orig = s
    for h in HOSTS:
        s = s.replace(h, 'invalid.local')
    s = s.replace('raw.githubusercontent.com/mapix3/', 'invalid.local/mapix3/')
    if s != orig:
        p.write_text(s, encoding='utf-8')
        changed.append(str(p.relative_to(root)))

# 2) AyuGramSecurity entry points -> no-op (defense in depth beyond hosts).
sec = root / 'Swiftgram/SGSimpleSettings/Sources/AyuGramSecurity.swift'
if not sec.exists():
    print('ERROR: AyuGramSecurity.swift not found at', sec)
    sys.exit(1)
if True:
    s = sec.read_text(encoding='utf-8')
    orig = s
    def noop(pattern, repl, s):
        s2, n = re.subn(pattern, repl, s, count=1)
        if n != 1:
            print('ERROR: AyuGramSecurity entry point not found:', pattern)
            sys.exit(1)
        return s2
    s = noop(r'(public func start\(variant: String, statsEnabled: @escaping \(\) -> Bool\) \{)',
             r'\1\n        return // cnqz-clean: reporting disabled', s)
    s = noop(r'(public func refreshModeration\(force: Bool = false\) \{)',
             r'\1\n        return // cnqz-clean: remote ban check disabled', s)
    s = noop(r'(public func sendStats\(variant: String\) \{)',
             r'\1\n        return // cnqz-clean: stats disabled', s)
    s = noop(r'(public func noteAccount\(_ id: Int64\) \{)',
             r'\1\n        return // cnqz-clean: account hash collection disabled', s)
    s = noop(r'(private func post\(path: String, body: \[String: Any\], completion: @escaping \(Bool\) -> Void\) \{)',
             r'\1\n        completion(false); return // cnqz-clean', s)
    if s != orig:
        sec.write_text(s, encoding='utf-8')
        changed.append(str(sec.relative_to(root)) + ' (no-op entry points)')

print('PATCHED FILES:')
for c in sorted(set(changed)):
    print(' ', c)
# 3) Verify no live endpoint remains in Swift sources.
bad = []
for p in root.rglob('*.swift'):
    if '.git' in p.parts:
        continue
    t = p.read_text(encoding='utf-8', errors='ignore')
    for h in HOSTS:
        if h in t:
            bad.append(f'{p.relative_to(root)}: {h}')
print('REMAINING ENDPOINTS:', bad if bad else 'none')
sys.exit(1 if bad else 0)
