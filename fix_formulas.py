#!/usr/bin/env python3
"""
开题报告公式修正脚本 v2
- 替换所有公式为正确的LaTeX版本（从pandoc转OMML）
- 每个 m:r 内添加 <w:rPr> 设为 Times New Roman 斜体
- 每个公式段落添加右对齐编号
"""
import zipfile
import xml.etree.ElementTree as ET
import copy
import re

# Namespaces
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

def add_font_italic_to_mr(m_r_elem):
    """Add <w:rPr> with Times New Roman italic to an m:r element.
    Insert AFTER any existing m:rPr, BEFORE m:t."""
    
    # Check if w:rPr already exists
    existing = m_r_elem.find(W + 'rPr')
    if existing is not None:
        # Update existing
        rfonts = existing.find(W + 'rFonts')
        if rfonts is None:
            rfonts = ET.SubElement(existing, W + 'rFonts')
        rfonts.set(W + 'ascii', 'Times New Roman')
        rfonts.set(W + 'hAnsi', 'Times New Roman')
        rfonts.set(W + 'eastAsia', '宋体')
        
        # Add/update italic
        for old_i in list(existing.findall(W + 'i')):
            existing.remove(old_i)
        ET.SubElement(existing, W + 'i')
        return
    
    # Create new w:rPr
    wrpr = ET.Element(W + 'rPr')
    rfonts = ET.SubElement(wrpr, W + 'rFonts')
    rfonts.set(W + 'ascii', 'Times New Roman')
    rfonts.set(W + 'hAnsi', 'Times New Roman')
    rfonts.set(W + 'eastAsia', '宋体')
    ET.SubElement(wrpr, W + 'i')
    
    # Find where to insert: after m:rPr if exists, else at beginning
    insert_pos = 0
    for i, child in enumerate(m_r_elem):
        if child.tag == M + 'rPr':
            insert_pos = i + 1
            break
    
    m_r_elem.insert(insert_pos, wrpr)

def add_font_to_ctrlpr(math_elem):
    """Add w:rPr with TNR italic to all m:ctrlPr elements."""
    for cp in math_elem.iter(M + 'ctrlPr'):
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

def fix_omml(omml_elem):
    """Complete fix: add TNR italic font to all m:r and m:ctrlPr."""
    # Fix all m:r elements
    for mr in omml_elem.iter(M + 'r'):
        add_font_italic_to_mr(mr)
    
    # Fix all m:ctrlPr elements (for fraction bars, sums, etc.)
    add_font_to_ctrlpr(omml_elem)

def extract_omml_paras(docx_path):
    """Extract all oMathPara elements from a docx file."""
    with zipfile.ZipFile(docx_path, 'r') as z:
        with z.open('word/document.xml') as f:
            tree = ET.parse(f)
            root = tree.getroot()
    
    result = []
    for omathpara in root.iter(M + 'oMathPara'):
        result.append(copy.deepcopy(omathpara))
    return result

def make_formula_number_paragraph(number_str):
    """Create a w:p paragraph with right-aligned formula number."""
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

def process_document(input_path, formulas_docx_path, output_path):
    # Extract new OMML formulas from pandoc-generated docx
    new_omml_list = extract_omml_paras(formulas_docx_path)
    print(f"Extracted {len(new_omml_list)} OMML formulas from pandoc docx")
    
    # Apply font fix to all new formulas
    for omml in new_omml_list:
        fix_omml(omml)
    
    # Open original document
    with zipfile.ZipFile(input_path, 'r') as zin:
        file_contents = {}
        for name in zin.namelist():
            file_contents[name] = zin.read(name)
    
    root = ET.fromstring(file_contents['word/document.xml'])
    body = root.find('.//' + W + 'body')
    
    # Find all w:p elements containing m:oMathPara
    formula_paragraphs = []
    for p in body.iter(W + 'p'):
        if p.find('.//' + M + 'oMathPara') is not None:
            formula_paragraphs.append(p)
    
    print(f"Found {len(formula_paragraphs)} formula paragraphs in original")
    
    formula_numbers = ['1', '2', '3', '4', '5', '6', '7', '8']
    
    # Replace and add numbers
    for idx, old_p in enumerate(formula_paragraphs):
        if idx >= len(new_omml_list):
            print(f"WARNING: No replacement for formula {idx+1}")
            break
        
        new_omml = new_omml_list[idx]
        
        # Remove all children from old_p except pPr
        children_to_remove = []
        for child in old_p:
            if child.tag != W + 'pPr':
                children_to_remove.append(child)
        for c in children_to_remove:
            old_p.remove(c)
        
        # Ensure pPr has center alignment
        pPr = old_p.find(W + 'pPr')
        if pPr is None:
            pPr = ET.SubElement(old_p, W + 'pPr')
        jc = pPr.find(W + 'jc')
        if jc is None:
            jc = ET.SubElement(pPr, W + 'jc')
        jc.set(W + 'val', 'center')
        
        # Append new oMathPara
        old_p.append(new_omml)
        
        # Create and insert formula number paragraph
        num_p = make_formula_number_paragraph(formula_numbers[idx])
        
        # Find position in body to insert after old_p
        # old_p is inside a table cell, so we need to find its actual parent
        # Actually ET.iter traverses all descendants, so we need a different approach
        # Let's search for parent
        parent = None
        for potential_parent in body.iter():
            children = list(potential_parent)
            if old_p in children:
                parent = potential_parent
                pos = children.index(old_p) + 1
                parent.insert(pos, num_p)
                break
        
        if parent is None:
            print(f"WARNING: Could not find parent for formula paragraph {idx+1}")
            continue
        
        # For Jaccard formula (idx=0), add description text after number
        if idx == 0:
            desc_p = ET.Element(W + 'p')
            # Copy paragraph style from the parent (table cell) - left indent
            desc_pPr = ET.SubElement(desc_p, W + 'pPr')
            # Find the original text paragraph before this formula to copy its style
            # Just set basic properties
            spacing = ET.SubElement(desc_pPr, W + 'spacing')
            spacing.set(W + 'line', '440')
            spacing.set(W + 'lineRule', 'exact')
            ind = ET.SubElement(desc_pPr, W + 'ind')
            ind.set(W + 'firstLineChars', '200')
            ind.set(W + 'firstLine', '480')
            jc_desc = ET.SubElement(desc_pPr, W + 'jc')
            jc_desc.set(W + 'val', 'left')
            rPr = ET.SubElement(desc_pPr, W + 'rPr')
            rfonts = ET.SubElement(rPr, W + 'rFonts')
            rfonts.set(W + 'ascii', '宋体')
            rfonts.set(W + 'hAnsi', '宋体')
            rfonts.set(W + 'eastAsia', '宋体')
            sz = ET.SubElement(rPr, W + 'sz')
            sz.set(W + 'val', '24')
            
            r = ET.SubElement(desc_p, W + 'r')
            rPr2 = ET.SubElement(r, W + 'rPr')
            rfonts2 = ET.SubElement(rPr2, W + 'rFonts')
            rfonts2.set(W + 'ascii', '宋体')
            rfonts2.set(W + 'hAnsi', '宋体')
            rfonts2.set(W + 'eastAsia', '宋体')
            sz2 = ET.SubElement(rPr2, W + 'sz')
            sz2.set(W + 'val', '24')
            
            t = ET.SubElement(r, W + 't')
            t.text = '当 J(A, B) ≥ 0.8 时，判定为同一事件。'
            
            # Insert after the number paragraph we just inserted
            parent_after_num = None
            for pot in body.iter():
                kids = list(pot)
                if num_p in kids:
                    parent_after_num = pot
                    pos = kids.index(num_p) + 1
                    parent_after_num.insert(pos, desc_p)
                    break
    
    # Write modified XML
    new_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    
    # ET.tostring might not include all namespace declarations
    # Let's manually fix the XML to ensure proper ns prefixes
    xml_str = new_xml.decode('utf-8')
    
    # Check if namespace declarations are present
    if 'xmlns:m=' not in xml_str:
        # Find the opening tag and add namespace
        xml_str = xml_str.replace(
            '<w:document ',
            '<w:document xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        )
    if 'xmlns:w=' not in xml_str:
        xml_str = xml_str.replace(
            '<w:document ',
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        )
    
    file_contents['word/document.xml'] = xml_str.encode('utf-8')
    
    # Write output
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in file_contents.items():
            zout.writestr(name, data)
    
    print(f"\nWritten to {output_path}")
    
    # Verify
    verify_output(output_path)

def verify_output(output_path):
    with zipfile.ZipFile(output_path, 'r') as z:
        with z.open('word/document.xml') as f:
            content = f.read().decode('utf-8')
    
    tnr = content.count('Times New Roman')
    italic = content.count('<w:i')
    cambria = content.count('Cambria Math')
    
    print(f"\nVerification:")
    print(f"  Times New Roman: {tnr}")
    print(f"  Italic markers: {italic}")
    print(f"  Cambria Math remaining: {cambria}")
    
    for n in range(1, 9):
        n_str = f'({n})'
        found = n_str in content
        print(f"  Formula number {n_str}: {'FOUND' if found else 'MISSING!'}")

if __name__ == '__main__':
    process_document(
        '/workspace/开题报告.docx',
        '/workspace/formulas.docx',
        '/workspace/开题报告_公式修正.docx'
    )
