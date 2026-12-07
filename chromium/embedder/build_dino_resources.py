#!/usr/bin/env python3
# Copyright 2026 The Chromium Authors
# Use of this source code is governed by a BSD-style license in LICENSE.
"""Inline the pinned upstream offline game without packaging unrelated UIs."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True,type=Path)
    parser.add_argument('--gen',required=True,type=Path)
    parser.add_argument('--optimize',required=True,choices=('true','false'))
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--depfile',required=True,type=Path)
    args=parser.parse_args()
    source=args.source.resolve()
    sys.path[:0]=[str(source/'tools/grit'),str(source/'build')]
    from grit.format import html_inline
    from grit.node.base import Node
    import action_helpers
    class Conditions:
        def EvaluateCondition(self,expression):
            return Node.EvaluateExpression(expression,{'optimize_webui':args.optimize=='true'},'linux')
    os.environ['root_gen_dir']=str(args.gen.resolve())
    template=source/'components/neterror/resources/neterror.html'
    result=html_inline.DoInline(str(template),Conditions())
    text=result.inlined_data
    if not isinstance(text,str) or len(text.encode('utf-8'))>512*1024 or ')PB_DINO"' in text:
        raise ValueError('Unexpected upstream dino resource size or delimiter')
    # The original runner, sprites, sounds and notices are preserved by GRIT.
    output=('// Copyright 2014 The Chromium Authors\n'
            '// Use of this source code is governed by the BSD-style Chromium LICENSE.\n'
            '#ifndef PEN_BROWSER_DINO_RESOURCES_H_\n#define PEN_BROWSER_DINO_RESOURCES_H_\n'
            'namespace pen { inline constexpr char kDinoResource[]=R"PB_DINO('+text+
            ')PB_DINO"; }\n#endif\n').encode('utf-8')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=args.output.parent,delete=False) as stream:
        temporary=Path(stream.name)
        try:
            stream.write(output);stream.flush();os.fchmod(stream.fileno(),0o644)
            os.replace(temporary,args.output)
        finally:
            temporary.unlink(missing_ok=True)
    inputs=set(result.inlined_files)|{str(template),str(Path(__file__).resolve())}
    inputs.update(str(Path(m.__file__).resolve()) for m in tuple(sys.modules.values())
                  if getattr(m,'__file__',None) and str(m.__file__).startswith(str(source/'tools/grit')))
    action_helpers.write_depfile(str(args.depfile),str(args.output),[os.path.relpath(path) for path in inputs])

if __name__=='__main__':main()
