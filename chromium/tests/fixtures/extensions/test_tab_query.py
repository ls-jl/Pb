"""Run actual tab query/redaction helpers with explicit Chromium boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]


def method(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


class TabQuery(unittest.TestCase):
    def test_actual_queries_and_reply_event_redaction(self):
        source = (ROOT / 'chromium/embedder/pen_extensions_tab_api.cc').read_text()
        code = Path(__file__).with_name('tab_query_fixture.cc').read_text()
        for name, signature in {
            'MAY_READ': 'bool MayRead(',
            'VALID_SNAPSHOT': 'bool ValidSnapshot(',
            'SCRUB': 'api::tabs::Tab Scrub(',
            'TAB_VALUE': 'base::DictValue TabValue(',
            'MATCH': 'bool Match(',
            'QUERY': 'bool MatchesQuery(',
            'EVENT_ARGUMENTS': 'std::optional<base::ListValue> EventArguments(',
        }.items():
            code = code.replace('PRODUCTION_' + name, method(source, signature))
        with tempfile.TemporaryDirectory(prefix='pen-tab-query-') as temporary:
            path = Path(temporary) / 'test.cc'
            binary = path.with_suffix('')
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                            '-Werror', '-fsanitize=address,undefined', '-fno-pie',
                            '-no-pie', str(path), '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                           env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                    UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
