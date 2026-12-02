"""Create the two fictional handover PDFs used by the PLC IDTA example."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from PIL import ImageCms
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, TextStringObject,
)
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def handover_pdf(title, doc_id, wiring=False):
    fonts = Path(reportlab.__file__).parent / 'fonts'
    for name, filename in (('ExampleText', 'Vera.ttf'), ('ExampleBold', 'VeraBd.ttf')):
        pdfmetrics.registerFont(TTFont(name, str(fonts / filename)))

    raw = BytesIO()
    page = canvas.Canvas(raw, pagesize=(595, 842), initialFontName='ExampleText',
                         pdfVersion=(1, 7), invariant=True)
    ink, muted, blue, pale = map(HexColor, ('#172839', '#4D6576', '#146C81', '#EAF5F7'))

    def line(x, y, value, size=11, font='ExampleText', color=ink):
        page.setFont(font, size)
        page.setFillColor(color)
        page.drawString(x, y, value)

    page.setFillColor(blue)
    page.rect(0, 820, 595, 22, fill=1, stroke=0)
    line(48, 772, 'PLC SET A  /  HANDOVER', 10, 'ExampleBold', blue)
    line(48, 732, title, 28, 'ExampleBold')
    line(48, 701, f'{doc_id}   |   Revision 1.0   |   09 Nov 2026', 10, color=muted)
    page.setFillColor(pale)
    page.roundRect(48, 627, 499, 45, 8, fill=1, stroke=0)
    line(64, 645, 'Fictional training asset. For documentation practice only.', 11, 'ExampleBold')

    if wiring:
        line(48, 586, 'Functional connections', 16, 'ExampleBold')
        line(48, 560, 'The lines show functional paths for the fictional rack.', color=muted)
        page.setStrokeColor(blue)
        page.setLineWidth(1.5)
        page.line(297, 480, 297, 432)
        page.line(297, 372, 297, 345)
        page.line(165, 345, 429, 345)
        page.line(165, 345, 165, 319)
        page.line(429, 345, 429, 319)
        boxes = [
            (197, 480, 'Power module', 'Power path to the rack'),
            (197, 372, 'CPU A', 'Controller and rack bus'),
            (65, 259, 'Communication module', 'Logical uplink'),
            (329, 259, 'Input module', 'Logical field input'),
        ]
        for x, y, label, detail in boxes:
            page.setFillColor(white)
            page.roundRect(x, y, 200, 60, 7, fill=1, stroke=1)
            line(x + 13, y + 35, label, 10, 'ExampleBold')
            line(x + 13, y + 16, detail, 9, color=muted)
        line(48, 210, 'Use the verified drawings and terminal schedule for a real installation.', 10, color=muted)
    else:
        sections = [
            ('01  Identify the assembly', ['Find PLC_Set in the AASX and open HierarchicalStructures.',
                'The entry node groups the CPU, power, communication and input modules.']),
            ('02  Inspect the CPU', ['Open the separate CPU_A shell to read the Nameplate and TechnicalData.',
                'Match the CPU asset identifier to the corresponding entry in the assembly.']),
            ('03  Find handover records', ['Open HandoverDocumentation on PLC_Set and inspect the file references.',
                'The wiring overview describes the fictional functional connections.']),
            ('04  Record field evidence', ['For a real installation, record the verified firmware and installed modules.',
                'Use approved site documentation for setup and commissioning.']),
        ]
        for i, (heading, details) in enumerate(sections):
            y = 586 - 106 * i
            line(48, y, heading, 15, 'ExampleBold')
            for row, detail in enumerate(details):
                line(48, y - 27 - row * 18, detail, 10)

    page.setStrokeColor(pale)
    page.line(48, 100, 547, 100)
    line(48, 74, 'Example Controls  /  Fictional asset documentation', 9, color=muted)
    line(520, 74, '1 / 1', 9, color=muted)
    page.save()
    raw.seek(0)

    writer = PdfWriter(clone_from=raw)
    writer.pdf_header = '%PDF-1.7'
    writer.metadata = None
    writer.generate_file_identifiers()
    icc = DecodedStreamObject()
    icc.set_data(ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    icc[NameObject('/N')] = NumberObject(3)
    intent = DictionaryObject({
        NameObject('/Type'): NameObject('/OutputIntent'),
        NameObject('/S'): NameObject('/GTS_PDFA1'),
        NameObject('/OutputConditionIdentifier'): TextStringObject('sRGB'),
        NameObject('/DestOutputProfile'): writer._add_object(icc),
    })
    writer.root_object[NameObject('/OutputIntents')] = ArrayObject([intent])
    xmp = DecodedStreamObject()
    xmp[NameObject('/Type')] = NameObject('/Metadata')
    xmp[NameObject('/Subtype')] = NameObject('/XML')
    xmp.set_data(f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"
      xmlns:dc="http://purl.org/dc/elements/1.1/">
      <pdfaid:part>2</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance>
      <dc:format>application/pdf</dc:format>
      <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{escape(title)}</rdf:li></rdf:Alt></dc:title>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>""".encode('utf-8'))
    writer.root_object[NameObject('/Metadata')] = writer._add_object(xmp)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()
