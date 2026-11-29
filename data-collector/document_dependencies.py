"""Bounded offline dependency discovery from verified service archives."""
import io, re, zipfile, json
from xml.etree import ElementTree as ET
MAX_ITEM=2*1024*1024; MAX_XML=4*1024*1024
def xml_text(raw):
    if len(raw)>MAX_XML:raise ValueError('XML exceeds size limit')
    # Decode first, including UTF-16, so declaration/entity checks cannot be bypassed by NULs.
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):s=raw.decode('utf-16')
    elif raw.startswith(b'<\x00'):s=raw.decode('utf-16-le')
    elif raw.startswith(b'\x00<'):s=raw.decode('utf-16-be')
    else:s=raw.decode('utf-8-sig')
    if '\x00' in s or re.search(r'<!\s*(?:DOCTYPE|ENTITY)',s,re.I):raise ValueError('XML DTD/entity declarations or NULs prohibited')
    root=ET.fromstring(s)
    # Preserve content, not active markup. Text view is deliberately not a factory layout.
    lines=[' '.join(t.split()) for t in root.itertext() if t.strip()]
    # Distinguish filenames for illustrations from document path IDs.
    refs=set(re.findall(r'(0900c8af[0-9a-f]{8})(?:_[0-9_]+)?\.(?:gif|png|jpe?g)',s,re.I))
    vcc=set(re.findall(r'VCC-[A-Za-z0-9-]{1,48}',s,re.I))
    return '\n'.join(lines), sorted(x.lower() for x in refs), sorted(vcc)

def decode_document(blob):
    if len(blob)>MAX_ITEM:raise ValueError('Document too large')
    if blob.startswith(b'PK\x03\x04'):
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            if len(infos)>24 or len(set(names))!=len(names) or sum(i.file_size for i in infos)>MAX_XML:raise ValueError('Nested document exceeds limits or contains duplicates')
            xml=[i for i in infos if not i.is_dir() and i.filename.lower().endswith('.xml')]
            if not xml:raise ValueError('No XML member in document ZIP')
            parts=[xml_text(z.read(i)) for i in xml]
    else:parts=[xml_text(blob)]
    text='\n\n'.join(p[0] for p in parts)
    if not text.strip():raise ValueError('Document contains no readable text')
    return text,sorted({x for p in parts for x in p[1]}),sorted({x for p in parts for x in p[2]})


def discover(path):
    from document_extract import check_bundle
    check_bundle(path)
    with zipfile.ZipFile(path) as z:
        m=json.loads(z.read('manifest.json')); found=[]
        for i in m['items']:
            if i['kind']!='document' or i['status']!='ok':continue
            try:
                _,graphics,refs=decode_document(z.read(i['member']))
                found.append(dict(document=i['reference'],graphics=graphics,documents=[r.upper() for r in refs if r.upper()!=i['reference'].upper()]))
            except (ValueError,UnicodeError,ET.ParseError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as e:found.append(dict(document=i['reference'],error=str(e)))
        return found

def plan(path):
    rows=discover(path)
    return {'references':rows,'graphics':sorted({g for r in rows for g in r.get('graphics',[])}),'documents':sorted({v for r in rows for v in r.get('documents',[])}),'note':'Discovered references only. Explicit extraction required; no automatic recursive document retrieval.'}
