# Reads only the O*NET and Census workbooks that fetch.py downloaded from its fixed host list.
# defusedxml is not used because it would be a new dependency (CLAUDE.md: ask Andrew first).
import zipfile, re, xml.etree.ElementTree as ET  # nosemgrep: python.lang.security.use-defused-xml.use-defused-xml
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
def col(ref):
    n=0
    for ch in re.match(r'[A-Z]+',ref).group(): n=n*26+ord(ch)-64
    return n-1
def sheets(path):
    z=zipfile.ZipFile(path)
    wb=ET.fromstring(z.read('xl/workbook.xml'))
    rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rmap={r.get('Id'):r.get('Target') for r in rels}
    return [(s.get('name'),'xl/'+rmap[s.get('{%s}id'%NS['r'])].lstrip('/').replace('xl/','')) for s in wb.find('m:sheets',NS)]
def rows(path, sheet=None):
    z=zipfile.ZipFile(path)
    ss=[]
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',NS):
            ss.append(''.join(t.text or '' for t in si.iter('{%s}t'%NS['m'])))
    name,target=[s for s in sheets(path) if sheet is None or s[0]==sheet][0]
    for _,el in ET.iterparse(z.open(target)):
        if el.tag=='{%s}row'%NS['m']:
            out={}
            for c in el.findall('m:c',NS):
                t=c.get('t'); v=c.find('m:v',NS)
                if t=='s': val=ss[int(v.text)]
                elif t=='inlineStr': val=''.join(x.text or '' for x in c.iter('{%s}t'%NS['m']))
                else: val=v.text if v is not None else None
                out[col(c.get('r'))]=val
            yield [out.get(i) for i in range(max(out)+1)] if out else []
            el.clear()
