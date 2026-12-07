import tempfile
from pathlib import Path
from PIL import Image
from desktop_pro.zanpath_pdf_pro import merge_pdfs, split_pdf, batch_compress_dir, images_to_pdf

def test_pdf_suite_end_to_end():
    root = Path(__file__).parent
    html = (root / 'index.html').read_text(encoding='utf-8')
    assert 'PDFLib' in html and 'runMerge' in html
    assert (root / 'pdf-lib.min.js').stat().st_size > 200000
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        img_dir = t / 'imgs'; img_dir.mkdir()
        for i, col in enumerate([(224,242,254), (186,230,253), (125,211,252)], 1):
            Image.new('RGB', (400, 300), col).save(img_dir / f'p{i}.jpg')
        pdf1 = t / 'a.pdf'
        r1 = images_to_pdf(img_dir, pdf1)
        assert r1['pages'] == 3
        pdf2 = t / 'b.pdf'
        r2 = split_pdf(pdf1, pdf2, '1-2', rotate=90)
        assert r2['pages'] == 2
        merged = t / 'merged.pdf'
        rm = merge_pdfs([pdf1, pdf2], merged)
        assert rm['pages'] == 5
        out_dir = t / 'comp'
        rows = batch_compress_dir(t, out_dir)
        assert len(rows) >= 3 and (out_dir / 'batch_compression_report.csv').exists()
    print('TEST_OK')

if __name__ == '__main__':
    test_pdf_suite_end_to_end()
