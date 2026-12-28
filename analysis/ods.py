"""Minimal, deterministic OpenDocument 1.3 writer for the SOL ledger.
No macros, embedded executables, external workbook links or network lookups.
"""
from dataclasses import dataclass
from html import escape
from pathlib import Path
import math
import re
import zipfile
from xml.etree import ElementTree as ET

MIME = 'application/vnd.oasis.opendocument.spreadsheet'
NS = {k: 'urn:oasis:names:tc:opendocument:xmlns:' + v + ':1.0' for k, v in {
    'office': 'office', 'table': 'table', 'text': 'text', 'style': 'style',
    'fo': 'xsl-fo-compatible', 'number': 'datastyle', 'config': 'config',
    'manifest': 'manifest'}.items()}
NS.update({'of': 'urn:oasis:names:tc:opendocument:xmlns:of:1.2',
           'xlink': 'http://www.w3.org/1999/xlink'})
PREFIX = '<?xml version="1.0" encoding="UTF-8"?>\n'
ATTRS = ' '.join('xmlns:%s="%s"' % entry for entry in NS.items())

def col(n):
    """Column number (1-based) to A1 label."""
    s = ''
    while n:
        n, d = divmod(n - 1, 26)
        s = chr(65 + d) + s
    return s

# Convert only cell/range tokens supplied by this builder. All other operators,
# functions and separators are already written in OpenFormula notation.
_TOKEN = re.compile(r"(?<![A-Za-z0-9_.])(?:([一-龥A-Za-z]+)!)?(\$?[A-Z]{1,3}\$?\d+)(?::(\$?[A-Z]{1,3}\$?\d+))?(?![A-Za-z0-9_])")
def of(expr):
    def match(m):
        sheet = "$'" + m[1] + "'." if m[1] else '.'
        return '[' + sheet + m[2] + (':' + sheet + m[3] if m[3] else '') + ']'
    return 'of:=' + _TOKEN.sub(match, expr)

@dataclass
class Cell:
    value: object
    style: str = 'txt'
    expr: str = ''
    link: str = ''
    validation: str = ''

def f(expr, value, style='num'):
    return Cell(value, style, expr)

def n(value, style='num'):
    return Cell(value, style)

def t(value, style='txt'):
    return Cell(value, style)

class Table:
    def __init__(self, name, widths, title='', subtitle='', freeze=(2,5), header=None):
        self.name = name
        self.widths = [.42] + list(widths)
        self.freeze = freeze
        self.rows = []
        if title:
            self.row([], .26)
            self.row([t(title, 'title')] + [t('', 'line') for _ in widths[1:]], .89)
            self.row([t(name, 'sub'), t(subtitle, 'sub')], .59)
            self.row([], .27)
        if header:
            self.header(header)

    def row(self, entries, height=.6, mark=False):
        assert len(entries) < len(self.widths), (self.name, len(entries), len(self.widths))
        cells = [t('x', 'marker') if mark else None]
        for c in entries:
            if c is None or isinstance(c, Cell):
                cells.append(c)
            elif isinstance(c, (float, int)):
                cells.append(n(c))
            else:
                cells.append(t(c))
        self.rows.append((cells, height))
        return self

    def header(self, entries):
        return self.row([t(v, 'head') for v in entries], .9)

    def band(self, section):
        return self.row([t(section, 'band')] + [t('', 'band') for _ in self.widths[2:]], .62, True)

    def gap(self):
        return self.row([], .23)

    def get(self, letter, row):
        idx = 0
        for v in letter:
            idx = 26 * idx + ord(v) - 64
        return self.rows[row - 1][0][idx - 1].value

def _formats():
    s = []
    for name, decimals in {'whole': 0, 'amount': 3, 'detail': 6, 'brief': 2, 'rate': 1, 'err': 9}.items():
        kind = 'percentage-style' if name == 'rate' else 'number-style'
        s.append(f'<number:{kind} style:name="{name}" number:language="en" number:country="US">'
                 f'<number:number number:decimal-places="{decimals}" number:min-integer-digits="1" number:grouping="true"/>'
                 + ('<number:text>%</number:text>' if name == 'rate' else '')
                 + f'</number:{kind}>')
    return ''.join(s)

def _style(name, fill='', color='#233B4D', align='start', fmt='', size=10,
           bold=False, wrap=False, line='', bad='', italic=False):
    data = f' style:data-style-name="{fmt}"' if fmt else ''
    bg = f' fo:background-color="{fill}"' if fill else ''
    border = f' fo:border-bottom="0.018cm solid {line}"' if line else ''
    weight = 'bold' if bold else 'normal'
    sep = ' fo:border-right="0.015cm solid #ffffff"' if name == 'head' else ''
    style = ' fo:font-style="italic"' if italic else ''
    mapping = f'<style:map style:condition="{escape(bad)}" style:apply-style-name="alert"/>' if bad else ''
    return (f'<style:style style:name="{name}" style:family="table-cell"{data}>'
            f'<style:table-cell-properties style:vertical-align="middle" fo:padding-left="0.105cm" fo:padding-right="0.105cm"'
            f' fo:wrap-option="{"wrap" if wrap else "no-wrap"}"{bg}{border}{sep}/>'
            f'<style:paragraph-properties fo:text-align="{align}"/>'
            f'<style:text-properties fo:font-family="Helvetica Neue" style:font-family-asian="PingFang SC"'
            f' fo:font-size="{size}pt" style:font-size-asian="{size}pt" fo:color="{color}"'
            f' fo:font-weight="{weight}" style:font-weight-asian="{weight}"{style}/>{mapping}</style:style>')

def _styles():
    a = [_formats(),
         _style('txt'), _style('wrap', wrap=True),
         _style('title', color='#19364A', size=14, bold=True, line='#A6C6D2'),
         _style('line', line='#A6C6D2'), _style('sub', color='#5A7382', italic=True),
         _style('marker', color='#ABBAC0', align='center'),
         _style('head', '#19364A', '#FFFFFF', 'center', bold=True, wrap=True),
         _style('band', '#DCEBF0', '#153D50', bold=True),
         _style('label', '#F0F5F7', '#19364A', bold=True),
         _style('link', color='#15597A'),
         _style('status', align='end', bad='cell-content()="异常"'),
         _style('supply', align='end', bad='cell-content()="欠供"'),
         _style('alert', '#FCE1DD', '#902C28', 'end', bold=True),
         _style('input', '#FFE3AC', '#744011', 'end', 'rate', bold=True),
         _style('badcount', align='end', fmt='whole', bad='cell-content()>0'),
         _style('err', align='end', fmt='err', bad='cell-content()>0.00001')]
    for name, fmt in [('num','amount'), ('int','whole'), ('raw','detail'), ('pct','rate'),
                      ('sum','brief'), ('key','whole'), ('result','amount')]:
        highlight = name in ('sum','key','result')
        a.append(_style(name, '#E9F2F5' if highlight else '', '#17374A',
                        'end', fmt, bold=highlight))
        a.append(_style(name + 'Alt', '#F4F8FA', '#17374A', 'end', fmt))
    return ''.join(a)

def _settings(tables):
    def item(key, kind, value):
        return f'<config:config-item config:name="{key}" config:type="{kind}">{value}</config:config-item>'
    out = [PREFIX, f'<office:document-settings {ATTRS} office:version="1.3"><office:settings>',
           '<config:config-item-set config:name="ooo:view-settings">',
           '<config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>',
           item('ViewId','string','view1'), item('ActiveTable','string',tables[0].name),
           item('ShowGrid','boolean','false'), item('ZoomValue','int',100),
           '<config:config-item-map-named config:name="Tables">']
    for table in tables:
        x, y = table.freeze
        out.append(f'<config:config-item-map-entry config:name="{table.name}">')
        for key, value, kind in [('CursorPositionX',1,'int'), ('CursorPositionY',1,'int'),
                                 ('HorizontalSplitMode',2 if x else 0,'short'),
                                 ('VerticalSplitMode',2 if y else 0,'short'),
                                 ('HorizontalSplitPosition',x,'int'),('VerticalSplitPosition',y,'int'),
                                 ('PositionLeft',0,'int'),('PositionRight',x,'int'),
                                 ('PositionTop',0,'int'),('PositionBottom',y,'int'),
                                 ('ActiveSplitRange',3 if x and y else 2,'short'),
                                 ('ShowGrid','false','boolean'),('ZoomValue',100,'int')]:
            out.append(item(key,kind,value))
        out.append('</config:config-item-map-entry>')
    out.append('</config:config-item-map-named></config:config-item-map-entry></config:config-item-map-indexed>'
               '</config:config-item-set></office:settings></office:document-settings>')
    return ''.join(out)

def _page():
    return (PREFIX + f'<office:document-styles {ATTRS} office:version="1.3"><office:styles>'
            '<style:style style:name="Source" style:family="text"><style:text-properties fo:color="#15597A"'
            ' style:text-underline-style="solid" style:text-underline-width="auto"/></style:style>'
            '</office:styles><office:automatic-styles><style:page-layout style:name="layout">'
            '<style:page-layout-properties fo:page-width="29.7cm" fo:page-height="21cm"'
            ' fo:margin="0.9cm" style:print-orientation="landscape" style:scale-to-X="1"'
            ' style:scale-to-Y="0" style:writing-mode="lr-tb" style:table-centering="horizontal"/>'
            '</style:page-layout></office:automatic-styles><office:master-styles>'
            '<style:master-page style:name="page" style:page-layout-name="layout">'
            '<style:header style:display="false"/><style:footer style:display="false"/>'
            '</style:master-page></office:master-styles></office:document-styles>')

def _cell(cell, no_cache):
    if cell is None:
        return '<table:table-cell/>'
    attr = ' table:style-name="' + cell.style + '"'
    if cell.value == '' and not cell.expr:
        return '<table:table-cell' + attr + '/>'
    if cell.validation:
        attr += f' table:content-validation-name="{cell.validation}"'
    if cell.expr:
        attr += ' table:formula="' + escape(of(cell.expr)) + '"'
        if no_cache:
            return '<table:table-cell' + attr + '/>'
    v = cell.value
    if isinstance(v, (float, int)):
        assert math.isfinite(v)
        attr += f' office:value-type="float" office:value="{v}"'
        text = str(v)
    else:
        text = escape(str(v))
        attr += ' office:value-type="string"'
        if cell.link:
            text = f'<text:a xlink:href="{escape(cell.link)}" xlink:type="simple" text:style-name="Source">{text}</text:a>'
    return f'<table:table-cell{attr}><text:p>{text}</text:p></table:table-cell>'

def _content(tables, no_cache):
    widths = sorted({w for s in tables for w in s.widths})
    heights = sorted({h for s in tables for _,h in s.rows})
    out = [PREFIX, f'<office:document-content {ATTRS} office:version="1.3"><office:automatic-styles>', _styles()]
    for x, width in enumerate(widths):
        out.append(f'<style:style style:name="c{x}" style:family="table-column">'
                   f'<style:table-column-properties style:column-width="{width}cm"/></style:style>')
    for i, height in enumerate(heights):
        out.append(f'<style:style style:name="h{i}" style:family="table-row">'
                   f'<style:table-row-properties style:row-height="{height}cm" style:use-optimal-row-height="false"/></style:style>')
    out.append('<style:style style:name="tab" style:family="table" style:master-page-name="page">'
               '<style:table-properties table:display="true"/></style:style>'
               '</office:automatic-styles><office:body><office:spreadsheet>'
               '<table:content-validations><table:content-validation table:name="rate_range" '
               'table:condition="of:cell-content-is-decimal-number() and cell-content-is-between(0,1)" '
               'table:allow-empty-cell="false" table:base-cell-address="$参数.$C$6">'
               '<table:error-message table:display="true" table:message-type="stop" table:title="回收率范围">'
               '<text:p>请输入 0% 至 100% 的数值。</text:p></table:error-message></table:content-validation>'
               '</table:content-validations>')
    for s in tables:
        out.append(f'<table:table table:name="{s.name}" table:style-name="tab">')
        for w in s.widths:
            out.append(f'<table:table-column table:style-name="c{widths.index(w)}"/>')
        for ri, (row,h) in enumerate(s.rows,1):
            if ri == 5 and s.freeze[1] == 5:
                out.append('<table:table-header-rows>')
            out.append(f'<table:table-row table:style-name="h{heights.index(h)}">')
            out.extend(_cell(c, no_cache) for c in row)
            out.append('</table:table-row>')
            if ri == 5 and s.freeze[1] == 5:
                out.append('</table:table-header-rows>')
        out.append('</table:table>')
    out.append('</office:spreadsheet></office:body></office:document-content>')
    return ''.join(out)

def write_ods(path, tables, no_cache=False):
    path = Path(path)
    xml = {'content.xml': _content(tables, no_cache), 'styles.xml': _page(), 'settings.xml': _settings(tables)}
    manifest = (PREFIX + f'<manifest:manifest xmlns:manifest="{NS["manifest"]}" manifest:version="1.3">'
                f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}" manifest:version="1.3"/>'
                + ''.join(f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="text/xml"/>' for name in xml)
                + '</manifest:manifest>')
    xml['META-INF/manifest.xml'] = manifest
    tmp = path.with_suffix(path.suffix + '.tmp')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(tmp,'w') as z:
            for name, body in {'mimetype': MIME, **xml}.items():
                info = zipfile.ZipInfo(name, date_time=(2026,12,28,0,0,0))
                info.compress_type = zipfile.ZIP_STORED if name == 'mimetype' else zipfile.ZIP_DEFLATED
                z.writestr(info,body.encode('utf-8'))
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None
            for name in xml:
                # Streaming well-formedness check bounds memory on 1,000-sol builds.
                with z.open(name) as member:
                    for _, element in ET.iterparse(member, events=('end',)):
                        element.clear()
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()
