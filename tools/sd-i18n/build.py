"""스타일대디 시안의 영어·일본어·중국어 페이지를 만든다.

한국어 index.html이 원본이다. 고칠 때는 한국어 페이지와 strings.py를 고친 뒤 이 파일을 다시 돌린다.
    python tools/sd-i18n/build.py
만들어지는 파일 (직접 고치지 않는다):
    sites/styledaddy-concept/{en,ja,zh}/index.html   → style-daddy.com/en/ …
    sites/styledaddy-sd1/{en,ja,zh}/index.html       → style-d.co.kr/en/ …
한국어 원본에는 언어 버튼과 hreflang이 없으면 넣어 준다.
번역되지 않은 한글이 남으면 그 줄을 알려 주고 실패한다 (주석은 빼고 본다).
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strings import T

SITES = {'styledaddy-concept': 'style-daddy.com', 'styledaddy-sd1': 'style-d.co.kr'}
LANGS = ['en', 'ja', 'zh']
COL = {'en': 1, 'ja': 2, 'zh': 3}
HTML_LANG = {'ko': 'ko', 'en': 'en', 'ja': 'ja', 'zh': 'zh-Hans'}
PATH = {'ko': '/', 'en': '/en/', 'ja': '/ja/', 'zh': '/zh/'}
SWITCH = [('ko', 'KO', '한국어'), ('en', 'EN', 'English'), ('ja', 'JA', '日本語'), ('zh', 'ZH', '简体中文')]
HANGUL = re.compile('[가-힣]')

LANGS_CSS = '''/* language switch */
.langs{display:flex;gap:2px;margin:0 6px 0 2px;padding:3px;border-radius:999px;background:rgba(255,255,255,.05)}
.langs a{font-size:11px;font-weight:600;letter-spacing:.05em;color:var(--mute);padding:6px 8px;border-radius:999px;transition:color .5s var(--ease),background .5s var(--ease)}
.langs a:hover{color:var(--ink)}
.langs a[aria-current]{color:#0B0A14;background:var(--ink)}
@media (max-width:900px){.langs{margin-left:auto}.langs a{padding:6px 7px}}

/* buttons */'''

# 일본어·중국어: 한글용 Pretendard에 없는 글자는 Noto로 채우고, keep-all은 CJK 문장을 줄바꿈 못 하게 하므로 끈다
CJK = {
  'ja': ('Noto+Sans+JP', 'Noto Sans JP'),
  'zh': ('Noto+Sans+SC', 'Noto Sans SC'),
}


def switch(cur):
  cur_attr = ' aria-current="true"'
  links = ''.join(
    f'<a href="{PATH[c]}" hreflang="{HTML_LANG[c]}" lang="{HTML_LANG[c]}" title="{t}"{cur_attr if c == cur else ""}>{k}</a>'
    for c, k, t in SWITCH)
  return f'<div class="langs" aria-label="Language">{links}</div>'


def alternates(host):
  return '\n'.join(
    [f'<link rel="alternate" hreflang="{HTML_LANG[c]}" href="https://{host}{PATH[c]}">' for c, _, _ in SWITCH]
    + [f'<link rel="alternate" hreflang="x-default" href="https://{host}/">'])


def prepare_ko(path, host):
  """한국어 원본에 언어 버튼·hreflang·lang 값을 넣는다 (이미 있으면 그대로)."""
  s = open(path, encoding='utf-8').read()
  s0 = s
  if '.langs{' not in s:
    s = s.replace('/* buttons */', LANGS_CSS, 1)
  if 'class="langs"' not in s:
    s = s.replace('  <a class="btn btn-p" href="#contact">', '  ' + switch('ko') + '\n  <a class="btn btn-p" href="#contact">', 1)
  if 'hreflang="x-default"' not in s:
    s = re.sub(r'(<meta property="og:url"[^>]*>\n)', lambda m: m.group(1) + alternates(host) + '\n', s, count=1)
  if 'name="lang"' not in s:
    s = re.sub(r'(<input type="hidden" name="type" value="(?:brand|creator)">)', r'\1<input type="hidden" name="lang" value="ko">', s)
  for need in ['class="langs"', 'hreflang="x-default"', 'name="lang"']:
    assert need in s, f'{path}: {need} 를 넣지 못했다'
  if s != s0:
    open(path, 'w', encoding='utf-8', newline='').write(s)
  return s


def translate(src, lang, host):
  s = src
  # 언어 버튼은 언어마다 새로 넣는다 (한국어 제목 '한국어'가 남은 한글 검사에 걸리지 않게 먼저 뺀다)
  s = re.sub(r'<div class="langs" aria-label="Language">.*?</div>', '@@LANGS@@', s, count=1)

  # 조회수 카운트업: 만 → M / 万
  if lang == 'en':
    s = s.replace('TARGET=567.6', 'TARGET=5.676').replace(".toFixed(1)+'만'", ".toFixed(2)+'M'")
  else:
    s = s.replace(".toFixed(1)+'만'", ".toFixed(1)+'万'")

  for row in sorted(T, key=lambda r: -len(r[0])):
    s = s.replace(row[0], row[COL[lang]])

  s = s.replace('<html lang="ko">', f'<html lang="{HTML_LANG[lang]}">', 1)
  s = s.replace(f'<meta property="og:url" content="https://{host}/">', f'<meta property="og:url" content="https://{host}{PATH[lang]}">', 1)
  s = s.replace(f'<link rel="canonical" href="https://{host}/">', f'<link rel="canonical" href="https://{host}{PATH[lang]}">', 1)
  s = s.replace('name="lang" value="ko"', f'name="lang" value="{lang}"')
  s = s.replace('@@LANGS@@', switch(lang), 1)

  # 하위 폴더에서 열리므로 상대 경로를 한 단계 올린다 (https://… 안의 /assets/는 건드리지 않는다)
  s = re.sub(r'([\"\'`(])assets/', r'\1../assets/', s)
  s = s.replace('href="favicon.svg"', 'href="../favicon.svg"')

  # 문단 마지막 줄에 한두 글자만 남지 않게 (Chrome 117+, 그 밖의 브라우저는 평소대로)
  s = s.replace('</head>', '<style>p,.lede,.sub,.big{text-wrap:pretty}</style>\n</head>', 1)

  if lang in CJK:
    q, fam = CJK[lang]
    extra = (f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family={q}:wght@400;500;600;700&display=swap">\n'
             f'<style>body{{font-family:"Pretendard Variable",Pretendard,"{fam}",sans-serif}}'
             f'*{{word-break:normal!important;line-break:strict}}'
             # 제목은 조금 줄여 한 줄에 더 들어가게 하고, 마지막 줄에 한두 글자만 남지 않게 고르게 나눈다
             'h1,h2,h3,h4,.pt b,.pt small{text-wrap:balance}h2{font-size:clamp(30px,3.1vw,48px)}'
             # 일본어는 문절 단위로 줄을 바꾼다 (Chrome·Edge 119+. 그 밖의 브라우저는 글자 단위)
             + ('h1,h2,h3,h4,p,b,small,.lead,.k,.who,.sub{word-break:auto-phrase!important}' if lang == 'ja' else '')
             + '</style>\n')
    s = s.replace('</head>', extra + '</head>', 1)

  # 남은 한글 검사 (CSS·JS 주석과 HTML 주석은 뺀다)
  body = re.sub(r'/\*.*?\*/|<!--.*?-->', '', s, flags=re.S)
  body = re.sub(r'(?m)^\s*//.*$', '', body)
  # 언어 버튼의 "한국어"는 일부러 남긴다
  left = [ln.strip()[:160] for ln in body.splitlines() if HANGUL.search(ln) and 'class="langs"' not in ln]
  return s, left


def main():
  bad = 0
  for folder, host in SITES.items():
    ko_path = os.path.join(ROOT, 'sites', folder, 'index.html')
    src = prepare_ko(ko_path, host)
    for lang in LANGS:
      out, left = translate(src, lang, host)
      if left:
        bad += 1
        print(f'[{folder}/{lang}] 번역되지 않은 한글:')
        for ln in left:
          print('   ', ln)
      d = os.path.join(ROOT, 'sites', folder, lang)
      os.makedirs(d, exist_ok=True)
      open(os.path.join(d, 'index.html'), 'w', encoding='utf-8', newline='').write(out)
      print(f'wrote sites/{folder}/{lang}/index.html')
  if bad:
    sys.exit(1)


if __name__ == '__main__':
  main()
