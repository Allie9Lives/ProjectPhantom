"""Place the teacher's drawn signature on the original transient request."""
import base64
import binascii
import io
from datetime import date

from PIL import Image, ImageChops
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def signature_image(value):
    if not isinstance(value, str) or not value.startswith('data:image/png;base64,') or len(value) > 300000:
        raise ValueError('Draw your signature before approving the request.')
    try:
        content = base64.b64decode(value.split(',', 1)[1], validate=True)
        with Image.open(io.BytesIO(content)) as source:
            if source.format != 'PNG' or source.width > 1800 or source.height > 600:
                raise ValueError('Invalid signature image.')
            image = source.convert('RGBA')
        white = Image.new('RGBA', image.size, 'white')
        white.alpha_composite(image)
        bounds = ImageChops.difference(white.convert('RGB'), Image.new('RGB', image.size, 'white')).getbbox()
        if not bounds or (bounds[2] - bounds[0]) < 5 or (bounds[3] - bounds[1]) < 2:
            raise ValueError('Draw your signature before approving the request.')
        output = io.BytesIO()
        image.crop(bounds).save(output, format='PNG')
        return output.getvalue()
    except (binascii.Error, OSError, Image.DecompressionBombError) as error:
        raise ValueError('Could not read the signature. Clear it and draw again.') from error


def sign_request(original, signature):
    try:
        reader = PdfReader(io.BytesIO(original))
        writer = PdfWriter()
        writer.clone_document_from_reader(reader)
        name = 'Faculty Advisor Signature (Required)'
        date_name = 'Faculty Advisor Signature: Date'
        fields = writer.get_fields() or {}
        if name not in fields or date_name not in fields:
            raise ValueError('This PDF is missing the faculty signature fields. Ask the student to submit the current transient form.')
        if fields[name].get('/V'):
            raise ValueError('This PDF already contains a faculty signature. Submit an unsigned original for a new review.')
        found = False
        for page in writer.pages:
            for reference in list(page.get('/Annots', [])):
                widget = reference.get_object()
                if widget.get('/T') != name:
                    continue
                x1, y1, x2, y2 = map(float, widget['/Rect'])
                image = ImageReader(io.BytesIO(signature))
                width, height = image.getSize()
                scale = min((x2 - x1 - 4) / width, (y2 - y1 - 2) / height)
                width, height = width * scale, height * scale
                overlay = io.BytesIO()
                canvas = Canvas(overlay, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
                canvas.drawImage(image, x1 + 2, y1 + (y2 - y1 - height) / 2,
                                 width=width, height=height, mask='auto')
                canvas.save()
                page.merge_page(PdfReader(overlay).pages[0])
                page['/Annots'].remove(reference)
                found = True
        if not found:
            raise ValueError('The faculty signature field could not be located in this PDF.')
        form = writer.root_object['/AcroForm']
        form[NameObject('/Fields')] = ArrayObject([field for field in form['/Fields'] if field.get_object().get('/T') != name])
        writer.update_page_form_field_values(None, {date_name: date.today().strftime('%m/%d/%Y')}, auto_regenerate=False)
        output = io.BytesIO()
        writer.write(output)
        return output.getvalue()
    except ValueError:
        raise
    except Exception as error:
        raise ValueError('Could not prepare the signed PDF. The request was not approved. Ask the student to resubmit the current form.') from error
