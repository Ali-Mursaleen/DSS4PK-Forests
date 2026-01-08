#!/usr/bin/env python3
"""Strip only comments (tokens of type COMMENT) from Python source files while preserving docstrings and formatting.
Usage: python tools/strip_comments.py [path...]
If no paths given, applies to app.py, modules, and scripts folders.
"""
import io
import os
import sys
import tokenize

TARGETS = sys.argv[1:] or ['app.py', 'modules', 'scripts']

def strip_comments_from_source(src_bytes):
    out = io.BytesIO()
    g = tokenize.tokenize(io.BytesIO(src_bytes).readline)
    tokens = []
    try:
        for toknum, tokval, start, end, line in g:
            if toknum == tokenize.COMMENT:
                # drop comment tokens entirely
                continue
            tokens.append((toknum, tokval))
    except tokenize.TokenError:
        # return original if tokenization fails
        return src_bytes
    # untokenize
    try:
        out_bytes = tokenize.untokenize(tokens)
        return out_bytes
    except Exception:
        return src_bytes

changed = []
for t in TARGETS:
    if os.path.isfile(t) and t.endswith('.py'):
        paths = [t]
    elif os.path.isdir(t):
        paths = []
        for root, dirs, files in os.walk(t):
            # skip virtualenvs
            if '.venv' in root.split(os.sep):
                continue
            for f in files:
                if f.endswith('.py'):
                    paths.append(os.path.join(root, f))
    else:
        print(f"Skipping unknown path: {t}")
        continue
    for p in paths:
        with open(p, 'rb') as fh:
            orig = fh.read()
        new = strip_comments_from_source(orig)
        if new != orig:
            with open(p, 'wb') as fh:
                fh.write(new)
            changed.append(p)

print('Files changed:', changed)

if changed:
    sys.exit(0)
else:
    sys.exit(0)
