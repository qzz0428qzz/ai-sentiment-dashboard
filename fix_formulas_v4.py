#!/usr/bin/env python3
"""
开题报告公式修正 v4
用 pandoc 生成 OMML（渲染最可靠），编号改为 (4.1)~(4.8)
"""
import zipfile
import xml.etree.ElementTree as ET
import copy

NS_W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS_M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
NS_R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
XML_NS = 'http://www.w3.org/XML/1998/namespace'

ET.register_namespace('w', NS_W)
ET.register_namespace('m', NS_M)
ET.register_namespace('r', NS_R)
ET.register_namespace('xml', XML_NS)

W = '{%s}' % NS_W
M = '{%s}' % NS_M

def extract_omml_paras(docx_path):
    with zipfile.ZipFile(docx_path, 'r') as z:
        with z.open('word/document.xml') as f:
            tree = ET.parse(f)
            root = tree.getroot()
    return [copy.deepcopy(op) for op in root.iter(M + 'oMathPara')]

def fix_fonts_in_omml(elem):
    """Add Times New Roman italic to all m:r in OMML."""
    for mr in elem.iter(M + 'r'):
        existing_wrpr = mr.find(W + 'rPr')
        if existing_wrpr is not None:
            rfonts = existing_wrpr.find(W + 'rFonts')
            if rfonts is None:
                rfonts = ET.SubElement(existing_wrpr, W + 'rFonts')
            rfonts.set(W + 'ascii', 'Times New Roman')
            rfonts.set(W + 'hAnsi', 'Times New Roman')
            rfonts.set(W + 'eastAsia', '宋体')
            if existing_wrpr.find(W + 'i') is None:
                ET.SubElement(existing_wrpr, W + 'i')
        else:
            wrpr = ET.Element(W + 'rPr')
            rfonts = ET.SubElement(wrpr, W + 'rFonts')
            rfonts.set(W + 'ascii', 'Times New Roman')
            rfonts.set(W + 'hAnsi', 'Times New Roman')
            rfonts.set(W + 'eastAsia', '宋体')
            ET.SubElement(wrpr, W + 'i')
            # Insert after any m:rPr
            insert_pos = 0
            for i, child in enumerate(mr):
                if child.tag == M + 'rPr':
                    insert_pos = i + 1
                    break
            mr.insert(insert_pos, wrpr)
    
    # Also fix ctrlPr
    for cp in elem.iter(M + 'ctrlPr'):
        wrpr = cp.find(W + 'rPr')
        if wrpr is None:
            wrpr = ET.SubElement(cp, W + 'rPr')
        rfonts = wrpr.find(W + 'rFonts')
        if rfonts is None:
            rfonts = ET.SubElement(wrpr, W + 'rFonts')
        rfonts.set(W + 'ascii', 'Times New Roman')
        rfonts.set(W + 'hAnsi', 'Times New Roman')
        rfonts.set(W + 'eastAsia', '宋体')
        if wrpr.find(W + 'i') is None:
            ET.SubElement(wrpr, W + 'i')

def make_number_paragraph(number_str):
    p = ET.Element(W + 'p')
    pPr = ET.SubElement(p, W + 'pPr')
    jc = ET.SubElement(pPr, W + 'jc')
    jc.set(W + 'val', 'right')
    r = ET.SubElement(p, W + 'r')
    rPr = ET.SubElement(r, W + 'rPr')
    rfonts = ET.SubElement(rPr, W + 'rFonts')
    rfonts.set(W + 'ascii', 'Times New Roman')
    rfonts.set(W + 'hAnsi', 'Times New Roman')
    rfonts.set(W + 'eastAsia', '宋体')
    ET.SubElement(rPr, W + 'i')
    t = ET.SubElement(r, W + 't')
    t.text = '(' + number_str + ')'
    t.set('{%s}space' % XML_NS, 'preserve')
    return p

def make_desc_para(text):
    p = ET.Element(W + 'p')
    pPr = ET.SubElement(p, W + 'pPr')
    spacing = ET.SubElement(pPr, W + 'spacing')
    spacing.set(W + 'line', '440')
    spacing.set(W + 'lineRule', 'exact')
    ind = ET.SubElement(pPr, W + 'ind')
    ind.set(W + 'firstLineChars', '200')
    ind.set(W + 'firstLine', '480')
    jc = ET.SubElement(pPr, W + 'jc')
    jc.set(W + 'val', 'left')
    r = ET.SubElement(p, W + 'r')
    rPr = ET.SubElement(r, W + 'rPr')
    rfonts = ET.SubElement(rPr, W + 'rFonts')
    rfonts.set(W + 'ascii', '宋体')
    rfonts.set(W + 'hAnsi', '宋体')
    rfonts.set(W + 'eastAsia', '宋体')
    sz = ET.SubElement(rPr, W + 'sz')
    sz.set(W + 'val', '24')
    t = ET.SubElement(r, W + 't')
    t.text = text
    return p

def process(input_path, formulas_docx_path, output_path):
    new_omml_list = extract_omml_paras(formulas_docx_path)
    print(f"Extracted {len(new_omml_list)} OMML formulas from pandoc")
    
    for omml in new_omml_list:
        fix_fonts_in_omml(omml)
    
    with zipfile.ZipFile(input_path, 'r') as zin:
        file_contents = {name: zin.read(name) for name in zin.namelist()}
    
    root = ET.fromstring(file_contents['word/document.xml'])
    body = root.find('.//' + W + 'body')
    
    formula_paragraphs = []
    for p in body.iter(W + 'p'):
        if p.find('.//' + M + 'oMathPara') is not None:
            formula_paragraphs.append(p)
    
    print(f"Found {len(formula_paragraphs)} original formula paragraphs")
    
    numbers = ['4.1', '4.2', '4.3', '4.4', '4.5', '4.6', '4.7', '4.8']
    
    for idx, old_p in enumerate(formula_paragraphs):
        if idx >= len(new_omml_list):
            break
        new_omml = new_omml_list[idx]
        
        # Remove old children
        for child in list(old_p):
            if child.tag != W + 'pPr':
                old_p.remove(child)
        
        # Ensure center alignment
        pPr = old_p.find(W + 'pPr')
        if pPr is None:
            pPr = ET.SubElement(old_p, W + 'pPr')
        jc = pPr.find(W + 'jc')
        if jc is None:
            jc = ET.SubElement(pPr, W + 'jc')
        jc.set(W + 'val', 'center')
        
        old_p.append(new_omml)
        
        # Insert number paragraph
        num_p = make_number_paragraph(numbers[idx])
        
        for parent in body.iter():
            children = list(parent)
            if old_p in children:
                parent.insert(children.index(old_p) + 1, num_p)
                break
        
        # Formula 1: add description
        if idx == 0:
            desc = make_desc_para('当 J(A, B) ≥ 0.8 时，判定为同一事件。')
            for pot in body.iter():
                kids = list(pot)
                if num_p in kids:
                    pot.insert(kids.index(num_p) + 1, desc)
                    break
    
    # Write
    new_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    xml_str = new_xml.decode('utf-8')
    
    # Add missing namespaces
    if 'xmlns:m=' not in xml_str[:2000]:
        xml_str = xml_str.replace('<w:document ', 
            '<w:document xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" ')
    
    file_contents['word/document.xml'] = xml_str.encode('utf-8')
    
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in file_contents.items():
            zout.writestr(name, data)
    
    print(f"Written to {output_path}")

if __name__ == '__main__':
    process('/workspace/开题报告.docx', '/workspace/formulas.docx', '/workspace/开题报告_公式修正.docx')
