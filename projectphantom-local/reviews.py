"""Fill the supplied form's staff signature fields, preserving its pages."""
import io, base64, secrets, time, threading
from datetime import datetime, timezone
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, BooleanObject
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from PIL import Image
STORE={};LOCK=threading.Lock()
REQUIRED=['Student Name','UTampa ID (University of Tampa Identification) Number','Institution or Exam','Year','Semester of Attendance']

def parse(data):
    if not data.startswith(b'%PDF-'):raise ValueError('Choose a PDF file.')
    try:
        r=PdfReader(io.BytesIO(data),strict=False)
        if r.is_encrypted:raise ValueError('Encrypted PDFs are not supported.')
        if not 2<=len(r.pages)<=8:raise ValueError('Upload the complete exported UTampa form, including its policy page.')
        f=r.get_fields() or {}
        if any(k not in f for k in REQUIRED):raise ValueError('This is not a supported fillable UTampa export. Scanned or flattened PDFs need manual review outside this tool.')
        if any(v.get('/FT')=='/Sig' and v.get('/V') for v in f.values()):raise ValueError('This PDF has a certificate-based digital signature. Editing it could invalidate that signature; use your signing software instead.')
        if abs(float(r.pages[0].mediabox.width)-612)>1 or abs(float(r.pages[0].mediabox.height)-792)>1:raise ValueError('Unexpected form page size.')
        values={k:str(v.get('/V','')).lstrip('/') for k,v in f.items() if v.get('/FT')!='/Sig'}
        roles=[role for role,key in [('faculty','Faculty Advisor Signature (Required)'),('registrar','Registrar Signature (Required)')] if key in f]
        return r,values,roles
    except ValueError:raise
    except Exception:raise ValueError('The PDF could not be read. Use the original exported application.')

def add(data,username):
    r,values,roles=parse(data)
    with LOCK:
        for key in list(STORE):
            if STORE[key]['expires']<time.time():del STORE[key]
        if len(STORE)>=50:raise ValueError('The review workspace is full. Try again later.')
        owned=[key for key,v in STORE.items() if v['owner']==username]
        for key in owned:del STORE[key]
        ident=secrets.token_urlsafe(24);STORE[ident]={'owner':username,'data':data,'expires':time.time()+3600,'values':values,'roles':roles}
    return {'id':ident,'values':values,'roles':roles,'pages':len(r.pages)}
def get(ident,username):
    with LOCK:entry=STORE.get(ident)
    if not entry or entry['owner']!=username or entry['expires']<time.time():raise ValueError('The review expired. Upload the PDF again.')
    return entry

def export(entry,decision,role,name,reason,signature):
    if decision not in ('approve','reject') or role not in ('faculty','registrar'):raise ValueError('Choose a decision and signing role.')
    if role not in entry['roles']:raise ValueError('That role has already signed, or its signature field is missing.')
    if not name.strip() or len(name)>100:raise ValueError('Enter the reviewer’s name (up to 100 characters).')
    if decision=='reject' and not reason.strip():raise ValueError('Enter a rejection reason.')
    if len(reason)>2000:raise ValueError('Keep review notes under 2,000 characters.')
    if not signature.startswith('data:image/png;base64,'):raise ValueError('Draw your signature.')
    try:
        raw=base64.b64decode(signature.split(',',1)[1],validate=True)
        if len(raw)>1_000_000:raise ValueError()
        image=Image.open(io.BytesIO(raw));image.load()
        if image.width*image.height>2_000_000:raise ValueError()
        image=image.convert('RGBA');bbox=image.getchannel('A').getbbox()
        if not bbox:raise ValueError()
        image=image.crop(bbox)
    except Exception:raise ValueError('The drawn signature could not be read. Clear it and sign again.')
    r,_,_=parse(entry['data']);w=PdfWriter();w.clone_document_from_reader(r)
    # Remove document actions; preserve form values, content, and prior drawn signatures.
    w.root_object.pop(NameObject('/OpenAction'),None);w.root_object.pop(NameObject('/AA'),None)
    today=datetime.now().strftime('%m/%d/%Y');stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    label='Faculty Advisor' if role=='faculty' else 'Registrar';field=label+' Signature (Required)'
    if decision=='approve':
        rect=None
        for ref in w.pages[0].get('/Annots',[]):
            a=ref.get_object()
            if a.get('/T')==field:rect=[float(n) for n in a['/Rect']]
        if not rect:raise ValueError('Could not locate the official signature area.')
        x0,y0,x1,y1=rect
        expected=(207,191,482,207) if role=='faculty' else (124,112,487,128)
        if any(abs(a-b)>3 for a,b in zip(rect,expected)):raise ValueError('Unexpected signature field position; use the original form.')
        buf=io.BytesIO();c=Canvas(buf,pagesize=(612,792));height=min(20,y1-y0);width=min(x1-x0-4,height*image.width/image.height);height=width*image.height/image.width
        c.drawImage(ImageReader(image),x0+(x1-x0-width)/2,y0,width=width,height=height,mask='auto');c.save()
        w.pages[0].merge_page(PdfReader(buf).pages[0])
        # Remove only the role's empty signature widget/tree node after painting ink.
        from pypdf.generic import ArrayObject
        w.pages[0][NameObject('/Annots')]=ArrayObject([a for a in w.pages[0].get('/Annots',[]) if a.get_object().get('/T')!=field])
        tree=w.root_object['/AcroForm'];tree[NameObject('/Fields')]=ArrayObject([a for a in tree['/Fields'] if a.get_object().get('/T')!=field])
        w.update_page_form_field_values(None,{label+' Signature: Date':today},auto_regenerate=False)
    # A separate decision record avoids treating a rejection as an approval signature.
    buf=io.BytesIO();c=Canvas(buf,pagesize=(612,792));c.setFont('Helvetica-Bold',19);c.drawString(42,745,'Transient application review')
    from reportlab.platypus import Paragraph
    from reportlab.lib.styles import ParagraphStyle
    from xml.sax.saxutils import escape
    style=ParagraphStyle('review',fontName='Helvetica',fontSize=11,leading=15)
    y=710
    for text in [f'Decision: {"APPROVED" if decision=="approve" else "REJECTED"}',f'Review role: {label}',f'Reviewer: {name}',f'Account: {entry["owner"]}',f'Date: {stamp}',f'Student: {entry["values"].get("Student Name","")}',f'Institution: {entry["values"].get("Institution or Exam","")}', 'Faculty advisor approval does not replace Registrar review.' if role=='faculty' else 'Registrar review decision.', 'Notes: '+(reason or 'No additional notes.')]:
        para=Paragraph(escape(text),style);_,h=para.wrap(528,700)
        if y-h<135:c.showPage();y=745
        para.drawOn(c,42,y-h);y-=h+12
    width=min(250,55*image.width/image.height);height=width*image.height/image.width
    c.drawImage(ImageReader(image),42,max(55,y-height-10),width=width,height=height,mask='auto');c.save()
    for page in PdfReader(buf).pages:w.add_page(page)
    out=io.BytesIO();w.write(out);return out.getvalue()
