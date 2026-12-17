"""Render the five bundled reference notes without fetching any remote content."""
import html
import re


def inline(s):
    value = html.escape(s)
    value = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', value)
    return re.sub(r'\[([^\]\n]+)\]\((https://[^\s)]+)\)',
                  r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', value)


def document(name, text):
    parts = ['<!doctype html><html lang="zh-Hans"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<link rel="stylesheet" href="/style.css">',
             '<title>'+html.escape(name)+' · LAYAR MY</title>',
             '<article class="reading"><a href="/">← LAYAR MY</a>']
    block = None
    for line in text.splitlines()+[""]:
        if line.startswith('~~~') or line.startswith(chr(96)*3):
            parts.append('</code></pre>' if block=='pre' else '<pre><code>')
            block = None if block=='pre' else 'pre'
            continue
        if block=='pre':
            parts.append(html.escape(line)+'\n')
            continue
        table = line.startswith('|') and line.endswith('|')
        if block=='table' and not table:
            parts.append('</tbody></table></div>')
            block=None
        if table:
            cells=[s.strip() for s in line[1:-1].split('|')]
            if all(re.fullmatch(r':?-+:?',cell) for cell in cells):
                continue
            if not block:
                parts.append('<div class="grid-scroll" tabindex="0"><table><thead><tr>'+
                             ''.join('<th>'+inline(s)+'</th>' for s in cells)+'</tr></thead><tbody>')
                block='table'
            else:
                parts.append('<tr>'+''.join('<td>'+inline(s)+'</td>' for s in cells)+'</tr>')
        elif line.startswith('## '):
            parts.append('<h2>'+inline(line[3:])+'</h2>')
        elif line.startswith('# '):
            parts.append('<h1>'+inline(line[2:])+'</h1>')
        elif line.strip():
            parts.append('<p>'+inline(re.sub(r'^- ', '•　', line))+'</p>')
    return ''.join(parts+['</article></html>']).encode('utf-8')
