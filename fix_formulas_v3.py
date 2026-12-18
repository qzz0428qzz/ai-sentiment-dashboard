#!/usr/bin/env python3
"""
开题报告公式修正 v3 - 手写标准OMML
编号格式: (4.1) ~ (4.8)，带章节号
字体: Times New Roman 斜体（标准数学记号）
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

# ========== OMML BUILDING BLOCKS ==========

def make_math_rpr(is_function=False):
    """Create <w:rPr> for math runs. Functions like softmax, ln, mode are NOT italic."""
    rpr = ET.Element(W + 'rPr')
    rfonts = ET.SubElement(rpr, W + 'rFonts')
    rfonts.set(W + 'ascii', 'Times New Roman')
    rfonts.set(W + 'hAnsi', 'Times New Roman')
    if not is_function:
        ET.SubElement(rpr, W + 'i')
    return rpr

def make_mr(text, is_function=False):
    """Make <m:r> with text and font info."""
    mr = ET.Element(M + 'r')
    mr.append(make_math_rpr(is_function))
    mt = ET.SubElement(mr, M + 't')
    mt.text = text
    return mr

def make_mr_greek(char, is_function=False):
    """Make <m:r> for Greek letters."""
    return make_mr(char, is_function)

def make_sub(base_elem, sub_elems):
    """Make <m:sSub> - subscript. sub_elems can be a single element or list."""
    ssub = ET.Element(M + 'sSub')
    ssubPr = ET.SubElement(ssub, M + 'sSubPr')
    ctrlPr = ET.SubElement(ssubPr, M + 'ctrlPr')
    ctrlPr.append(make_math_rpr())
    ssub.append(base_elem)
    sub = ET.SubElement(ssub, M + 'sub')
    if isinstance(sub_elems, list):
        for e in sub_elems:
            sub.append(e)
    else:
        sub.append(sub_elems)
    return ssub

def make_sup(base_elem, sup_text):
    """Make <m:sSup> - superscript."""
    ssup = ET.Element(M + 'sSup')
    ssupPr = ET.SubElement(ssup, M + 'sSupPr')
    ctrlPr = ET.SubElement(ssupPr, M + 'ctrlPr')
    ctrlPr.append(make_math_rpr())
    ssup.append(base_elem)
    sup = ET.SubElement(ssup, M + 'sup')
    sup.append(make_mr(sup_text))
    return ssup

def make_subsup(base_mr, sub_text, sup_text):
    """Make <m:sSubSup> - subscript and superscript."""
    sss = ET.Element(M + 'sSubSup')
    sssPr = ET.SubElement(sss, M + 'sSubSupPr')
    ctrlPr = ET.SubElement(sssPr, M + 'ctrlPr')
    ctrlPr.append(make_math_rpr())
    sss.append(base_mr)
    sub = ET.SubElement(sss, M + 'sub')
    sub.append(make_mr(sub_text))
    sup = ET.SubElement(sss, M + 'sup')
    sup.append(make_mr(sup_text))
    return sss

def make_fraction(num_elems, den_elems):
    """Make <m:f> - fraction."""
    f = ET.Element(M + 'f')
    fPr = ET.SubElement(f, M + 'fPr')
    fPr_elem = ET.SubElement(fPr, M + 'type')
    fPr_elem.set(M + 'val', 'bar')
    num = ET.SubElement(f, M + 'num')
    for e in num_elems:
        num.append(e)
    den = ET.SubElement(f, M + 'den')
    for e in den_elems:
        den.append(e)
    return f

def make_delimiter(beg_char, end_char, inner_elems):
    """Make <m:d> - delimiter (parentheses, brackets, etc.)"""
    d = ET.Element(M + 'd')
    dPr = ET.SubElement(d, M + 'dPr')
    bc = ET.SubElement(dPr, M + 'begChr')
    bc.set(M + 'val', beg_char)
    ec = ET.SubElement(dPr, M + 'endChr')
    ec.set(M + 'val', end_char)
    ET.SubElement(dPr, M + 'sepChr').set(M + 'val', '')
    ET.SubElement(dPr, M + 'grow')
    inner = ET.SubElement(d, M + 'e')
    for e in inner_elems:
        inner.append(e)
    return d

def make_nary(symbol, sub_text, e_elems):
    """Make <m:nary> - sum, product, integral."""
    nary = ET.Element(M + 'nary')
    naryPr = ET.SubElement(nary, M + 'naryPr')
    chr_elem = ET.SubElement(naryPr, M + 'chr')
    chr_elem.set(M + 'val', symbol)
    loc = ET.SubElement(naryPr, M + 'limLoc')
    loc.set(M + 'val', 'undOvr')
    ctrlPr = ET.SubElement(naryPr, M + 'ctrlPr')
    ctrlPr.append(make_math_rpr())
    # subHide off, supHide on (limits under only)
    ET.SubElement(naryPr, M + 'subHide').set(M + 'val', 'off')
    ET.SubElement(naryPr, M + 'supHide').set(M + 'val', 'on')
    
    sub = ET.SubElement(nary, M + 'sub')
    sub.append(make_mr(sub_text))
    # sup: empty m:r with invisible space
    sup = ET.SubElement(nary, M + 'sup')
    sup_mr = ET.SubElement(sup, M + 'r')
    sup_mt = ET.SubElement(sup_mr, M + 't')
    sup_mt.text = '\u200b'  # zero-width space
    
    e = ET.SubElement(nary, M + 'e')
    for elem in e_elems:
        e.append(elem)
    return nary

def make_acc(char, inner_elem):
    """Make <m:acc> - accent (hat for y-hat)."""
    acc = ET.Element(M + 'acc')
    accPr = ET.SubElement(acc, M + 'accPr')
    chr_elem = ET.SubElement(accPr, M + 'chr')
    chr_elem.set(M + 'val', char)  # combining circumflex
    acc.append(inner_elem)
    return acc

def make_omath(elems):
    """Build complete oMathPara -> oMath with center alignment."""
    omathpara = ET.Element(M + 'oMathPara')
    omathparaPr = ET.SubElement(omathpara, M + 'oMathParaPr')
    jc = ET.SubElement(omathparaPr, M + 'jc')
    jc.set(M + 'val', 'center')
    
    omath = ET.SubElement(omathpara, M + 'oMath')
    for e in elems:
        omath.append(e)
    
    return omathpara

# ========== FORMULA 1: Jaccard ==========
# J(A,B) = |A ∩ B| / |A ∪ B|
def formula_1():
    elems = [
        make_mr('J'),
        make_delimiter('(', ')', [make_mr('A'), make_mr(','), make_mr('B')]),
        make_mr('='),
        make_fraction(
            [make_delimiter('|', '|', [make_mr('A'), make_mr('∩'), make_mr('B')])],
            [make_delimiter('|', '|', [make_mr('A'), make_mr('∪'), make_mr('B')])],
        ),
    ]
    return make_omath(elems)

# ========== FORMULA 2: TF-IDF ==========
# tfidf(t,d) = tf(t,d) / Σ_k tf(k,d) · ln(N / (1 + df(t)))
def formula_2():
    elems = [
        make_mr('tfidf'),
        make_delimiter('(', ')', [make_mr('t'), make_mr(','), make_mr('d')]),
        make_mr('='),
        make_fraction(
            [make_mr('tf'), make_delimiter('(', ')', [make_mr('t'), make_mr(','), make_mr('d')])],
            [make_nary('∑', 'k', [make_mr('tf'), make_delimiter('(', ')', [make_mr('k'), make_mr(','), make_mr('d')])])],
        ),
        make_mr('·'),
        make_mr('ln', is_function=True),
        make_fraction(
            [make_mr('N')],
            [make_mr('1'), make_mr('+'), make_mr('df'), make_delimiter('(', ')', [make_mr('t')])],
        ),
    ]
    return make_omath(elems)

# ========== FORMULA 3: Softmax + sentiment ==========
# p = softmax(W·h_{<[BOS_never_used_51bce0c785ca2f68081bfa7d91973934]>} + b),  s_i = p_{pos} - p_{neg} ∈ [-1, 1]
def formula_3():
    # h_{<[BOS_never_used_51bce0c785ca2f68081bfa7d91973934]>} - subscript CLS
    h_cls = make_sub(make_mr('h'), [make_mr('CLS', is_function=True)])
    
    # p_{pos}, p_{neg}
    p_pos = make_sub(make_mr('p'), [make_mr('pos', is_function=True)])
    p_neg = make_sub(make_mr('p'), [make_mr('neg', is_function=True)])
    
    # s_i
    s_i = make_sub(make_mr('s'), [make_mr('i')])
    
    elems = [
        make_mr('p'),
        make_mr('='),
        make_mr('softmax', is_function=True),
        make_delimiter('(', ')', [make_mr('W'), make_mr('·'), h_cls, make_mr('+'), make_mr('b')]),
        make_mr(','),
        make_mr(' '),  # quad space
        s_i,
        make_mr('='),
        p_pos,
        make_mr('−'),
        p_neg,
        make_mr('∈'),
        make_delimiter('[', ']', [make_mr('−'), make_mr('1'), make_mr(','), make_mr('1')]),
    ]
    return make_omath(elems)

# ========== FORMULA 4: Naive Bayes ==========
# P(c|d) ∝ P(c) · ∏_i P(w_i | c),  P(w|c) = (N(w,c)+1) / (N(c)+|V|)
def formula_4():
    # w_i subscript
    w_i = make_sub(make_mr('w'), [make_mr('i')])
    
    # P(w_i | c) using delimiter with vertical bar
    P_wi_c = make_delimiter('(', ')', [w_i, make_mr('|'), make_mr('c')])
    
    elems = [
        make_mr('P'),
        make_delimiter('(', ')', [make_mr('c'), make_mr('|'), make_mr('d')]),
        make_mr('∝'),
        make_mr('P'),
        make_delimiter('(', ')', [make_mr('c')]),
        make_mr('·'),
        make_nary('∏', 'i', [make_mr('P'), P_wi_c]),
        make_mr(','),
        make_mr(' '),
        make_mr('P'),
        make_delimiter('(', ')', [make_mr('w'), make_mr('|'), make_mr('c')]),
        make_mr('='),
        make_fraction(
            [make_mr('N'), make_delimiter('(', ')', [make_mr('w'), make_mr(','), make_mr('c')]), make_mr('+'), make_mr('1')],
            [make_mr('N'), make_delimiter('(', ')', [make_mr('c')]), make_mr('+'), make_delimiter('|', '|', [make_mr('V')])],
        ),
    ]
    return make_omath(elems)

# ========== FORMULA 5: Random Forest + Gini ==========
# ŷ = mode{ h_1(d), ..., h_B(d) },  Gini = 1 - ∑_k p_k^2
def formula_5():
    # ŷ (y with hat)
    y_hat = make_acc('̂', make_mr('y'))
    
    # h_1, h_B subscripts
    h1_d = make_sub(make_mr('h'), [make_mr('1')])
    h1_d_full = ET.Element(M + 'r')
    h1_d_full.append(make_math_rpr())
    h1_d_full.append(h1_d)
    # Actually let's restructure: need h_1 then (d)
    # Let me redo
    h1_full_elems = [make_sub(make_mr('h'), [make_mr('1')]), make_delimiter('(', ')', [make_mr('d')])]
    hB_full_elems = [make_sub(make_mr('h'), [make_mr('B')]), make_delimiter('(', ')', [make_mr('d')])]
    
    # p_k^2 subscript and superscript
    pk_sq = make_subsup(make_mr('p'), 'k', '2')
    
    elems = [
        y_hat,
        make_mr('='),
        make_mr('mode', is_function=True),
        make_delimiter('{', '}', h1_full_elems + [make_mr(','), make_mr('…'), make_mr(','), make_mr(' ')] + hB_full_elems),
        make_mr(','),
        make_mr(' '),
        make_mr('Gini', is_function=True),
        make_mr('='),
        make_mr('1'),
        make_mr('−'),
        make_nary('∑', 'k', [pk_sq]),
    ]
    return make_omath(elems)

# ========== FORMULA 6: F1 ==========
# F1 = 2PR / (P + R)
def formula_6():
    elems = [
        make_sub(make_mr('F'), make_mr('1')),
        make_mr('='),
        make_fraction(
            [make_mr('2'), make_mr('P'), make_mr('R')],
            [make_mr('P'), make_mr('+'), make_mr('R')],
        ),
    ]
    return make_omath(elems)

# ========== FORMULA 7: SI, H, E ==========
# SI_t = 50 + 50 × (∑ w_i s_i / ∑ w_i),  H_t = ln(1 + N_t),  E_t = −∑ π(k,t) ln π(k,t)
def formula_7():
    # SI_t, H_t, E_t, N_t
    SI_t = make_sub(make_mr('SI', is_function=True), [make_mr('t')])
    H_t = make_sub(make_mr('H'), [make_mr('t')])
    E_t = make_sub(make_mr('E'), [make_mr('t')])
    N_t = make_sub(make_mr('N'), [make_mr('t')])
    
    # w_i, s_i
    w_i = make_sub(make_mr('w'), [make_mr('i')])
    s_i = make_sub(make_mr('s'), [make_mr('i')])
    
    # w_i s_i combined
    wisi_list = [w_i, s_i]
    
    # π(k,t)
    pi_kt = make_mr('π')
    pi_kt_complete = [pi_kt, make_delimiter('(', ')', [make_mr('k'), make_mr(','), make_mr('t')])]
    
    elems = [
        SI_t,
        make_mr('='),
        make_mr('50'),
        make_mr('+'),
        make_mr('50'),
        make_mr('×'),
        make_fraction(
            [make_nary('∑', 'i', wisi_list)],
            [make_nary('∑', 'i', [w_i])],
        ),
        make_mr(','),
        make_mr(' '),
        H_t,
        make_mr('='),
        make_mr('ln', is_function=True),
        make_delimiter('(', ')', [make_mr('1'), make_mr('+'), N_t]),
        make_mr(','),
        make_mr(' '),
        E_t,
        make_mr('='),
        make_mr('−'),
        make_nary('∑', 'k', pi_kt_complete + [make_mr('ln', is_function=True), make_mr('π'), make_delimiter('(', ')', [make_mr('k'), make_mr(','), make_mr('t')])]),
    ]
    return make_omath(elems)

# ========== FORMULA 8: Regression ==========
# R_t = α + β_1 SI_{t-1} + β_2 H_{t-1} + β_3 R_{t-1} + ε_t
def formula_8():
    # R_t, ε_t
    R_t = make_sub(make_mr('R'), [make_mr('t')])
    eps_t = make_sub(make_mr('ε'), [make_mr('t')])
    
    # β_1, β_2, β_3 with subscript numbers
    b1 = make_sub(make_mr('β'), [make_mr('1')])
    b2 = make_sub(make_mr('β'), [make_mr('2')])
    b3 = make_sub(make_mr('β'), [make_mr('3')])
    
    # SI_{t-1} - subscript is "t-1"
    SI_tm1 = make_sub(make_mr('SI', is_function=True), [make_mr('t'), make_mr('−'), make_mr('1')])
    H_tm1 = make_sub(make_mr('H'), [make_mr('t'), make_mr('−'), make_mr('1')])
    R_tm1 = make_sub(make_mr('R'), [make_mr('t'), make_mr('−'), make_mr('1')])
    
    elems = [
        R_t,
        make_mr('='),
        make_mr('α'),
        make_mr('+'),
        b1,
        SI_tm1,
        make_mr('+'),
        b2,
        H_tm1,
        make_mr('+'),
        b3,
        R_tm1,
        make_mr('+'),
        eps_t,
    ]
    return make_omath(elems)

# ========== MAIN PROCESSING ==========

def make_number_paragraph(number_str):
    """Right-aligned number like (4.1)."""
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

def process(input_path, output_path):
    # Build all 8 formulas
    formulas = [
        formula_1(),
        formula_2(),
        formula_3(),
        formula_4(),
        formula_5(),
        formula_6(),
        formula_7(),
        formula_8(),
    ]
    
    # Formula numbers with chapter prefix
    numbers = ['4.1', '4.2', '4.3', '4.4', '4.5', '4.6', '4.7', '4.8']
    
    # Open original docx
    with zipfile.ZipFile(input_path, 'r') as zin:
        file_contents = {}
        for name in zin.namelist():
            file_contents[name] = zin.read(name)
    
    root = ET.fromstring(file_contents['word/document.xml'])
    body = root.find('.//' + W + 'body')
    
    # Find original formula paragraphs
    formula_paragraphs = []
    for p in body.iter(W + 'p'):
        if p.find('.//' + M + 'oMathPara') is not None:
            formula_paragraphs.append(p)
    
    print(f"Found {len(formula_paragraphs)} original formula paragraphs")
    
    for idx, old_p in enumerate(formula_paragraphs):
        if idx >= len(formulas):
            break
        
        new_formula = formulas[idx]
        
        # Remove old children except pPr
        children_to_remove = [c for c in old_p if c.tag != W + 'pPr']
        for c in children_to_remove:
            old_p.remove(c)
        
        # Ensure center alignment
        pPr = old_p.find(W + 'pPr')
        if pPr is None:
            pPr = ET.SubElement(old_p, W + 'pPr')
        jc = pPr.find(W + 'jc')
        if jc is None:
            jc = ET.SubElement(pPr, W + 'jc')
        jc.set(W + 'val', 'center')
        
        # Append new formula
        old_p.append(new_formula)
        
        # Create and insert number paragraph after this one
        num_p = make_number_paragraph(numbers[idx])
        
        # Find parent and position
        for parent in body.iter():
            children = list(parent)
            if old_p in children:
                pos = children.index(old_p) + 1
                parent.insert(pos, num_p)
                break
        
        # For formula 1 (Jaccard), add description after number
        if idx == 0:
            desc_p = make_description_para('当 J(A, B) ≥ 0.8 时，判定为同一事件。')
            for pot in body.iter():
                kids = list(pot)
                if num_p in kids:
                    pot.insert(kids.index(num_p) + 1, desc_p)
                    break
    
    # Write XML
    new_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    
    # Ensure namespace declarations
    xml_str = new_xml.decode('utf-8')
    for ns_prefix, ns_uri in [('xmlns:w', NS_W), ('xmlns:m', NS_M), ('xmlns:r', NS_R)]:
        if ns_prefix not in xml_str[:2000]:
            xml_str = xml_str.replace(
                '<w:document ',
                f'<w:document {ns_prefix}="{ns_uri}" '
            )
    
    file_contents['word/document.xml'] = xml_str.encode('utf-8')
    
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in file_contents.items():
            zout.writestr(name, data)
    
    print(f"Written to {output_path}")

def make_description_para(text):
    """Make a normal paragraph for formula description."""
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

if __name__ == '__main__':
    process('/workspace/开题报告.docx', '/workspace/开题报告_公式修正.docx')
