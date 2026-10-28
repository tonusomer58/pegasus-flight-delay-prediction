import re
from pathlib import Path

content = Path('src/ui/static/index.html').read_text(encoding='utf-8')
srcs = re.findall(r'src=["\']([^"\']+)["\']', content)
print(f"Total srcs found: {len(srcs)}")
for s in srcs:
    if '\n' in s or '\r' in s or ' ' in s or s.startswith('http://') or s.startswith('https://'):
        print('Suspicious src:', repr(s))
