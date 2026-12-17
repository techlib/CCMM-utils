import xml.etree.ElementTree as ET


def generate_plantuml_simple(xsd_file):
    ns = {'xs': 'http://www.w3.org/2001/XMLSchema'}

    try:
        tree = ET.parse(xsd_file)
        root = tree.getroot()
    except Exception as e:
        print(f"Chyba při čtení souboru: {e}")
        return

    global_elements = {}
    for el in root.findall("xs:element", ns):
        if el.get('name'):
            global_elements[el.get('name')] = el

    def get_lang_info(elem):
        """
        Zjistí, zda přímo daný element (nebo globální element, na který odkazuje přes ref)
        definuje atribut lang / xml:lang. Nekontroluje vnořené typy jiných elementů.
        """
        candidates = [elem]

        ref_name = elem.get('ref', '').split(':')[-1]
        if ref_name and ref_name in global_elements:
            candidates.append(global_elements[ref_name])

        has_optional = False
        for target in candidates:
            for attr in target.findall(".//xs:attribute", ns):
                attr_name = attr.get('name') or attr.get('ref', '').split(':')[-1]
                if attr_name in ('lang', 'xml:lang'):
                    if attr.get('use') == 'required':
                        return 'required'
                    has_optional = True

        return 'optional' if has_optional else None

    def format_lang_suffix(lang_state):
        if lang_state == 'required':
            return " **[@xml:lang: required]**"
        if lang_state == 'optional':
            return " [@xml:lang: optional]"
        return ""

    print("@startuml")
    print("skinparam classBackgroundColor #F9F9F9")
    print("hide circle")

    complex_types = root.findall(".//xs:complexType", ns)
    complex_types.sort(key=lambda x: x.get('name', '').lower())

    for c_type in complex_types:
        type_name = c_type.get('name')
        if not type_name:
            continue

        print(f'class "{type_name}" {{')

        items_to_print = []
        unique_keys = set()

        for container in c_type.iter():
            if container.tag.endswith('choice'):
                choice_elements = []
                min_occ = container.get('minOccurs', '1')
                max_occ = container.get('maxOccurs', '1')
                is_choice_mandatory = min_occ != '0'

                for elem in container.findall("xs:element", ns):
                    name = elem.get('name') or elem.get('ref', '').split(':')[-1]
                    if name not in unique_keys:
                        lang_suffix = format_lang_suffix(get_lang_info(elem))
                        choice_elements.append(f"**{name}**{lang_suffix}")
                        unique_keys.add(name)

                if choice_elements:
                    prefix = "*" if is_choice_mandatory else ""
                    choice_line = " | ".join(choice_elements)
                    cardinality = f"[{min_occ}..{max_occ}]"
                    sort_key = choice_elements[0].replace("*", "").lower()
                    items_to_print.append((sort_key, f"  {prefix} {choice_line} {cardinality}"))

            elif container.tag.endswith(('sequence', 'complexType', 'complexContent', 'extension')):
                for elem in container.findall("xs:element", ns):
                    name = elem.get('name') or elem.get('ref', '').split(':')[-1]
                    if name in unique_keys:
                        continue

                    unique_keys.add(name)
                    min_occ = elem.get('minOccurs', '1')
                    max_occ = elem.get('maxOccurs', '1')
                    is_mandatory = min_occ != '0'

                    prefix = "*" if is_mandatory else ""
                    bold = "**" if is_mandatory else ""
                    lang_suffix = format_lang_suffix(get_lang_info(elem))

                    line = f'  {prefix} {bold}{name}{bold} [{min_occ}..{max_occ}]{lang_suffix}'
                    items_to_print.append((name.lower(), line))

        direct_attrs = []
        for child in c_type:
            tag = child.tag.split('}')[-1]
            if tag == 'attribute':
                direct_attrs.append(child)
            elif tag in ('simpleContent', 'complexContent'):
                for sub in child:
                    sub_tag = sub.tag.split('}')[-1]
                    if sub_tag == 'attribute':
                        direct_attrs.append(sub)
                    elif sub_tag in ('extension', 'restriction'):
                        direct_attrs.extend(sub.findall("xs:attribute", ns))

        for attr in direct_attrs:
            attr_name = attr.get('name') or attr.get('ref', '').split(':')[-1]
            if not attr_name or attr_name in unique_keys:
                continue
            unique_keys.add(attr_name)

            is_mandatory = attr.get('use') == 'required'
            prefix = "*" if is_mandatory else ""
            bold = "**" if is_mandatory else ""
            line = f'  {prefix} {bold}{attr_name}{bold} (attr)'
            items_to_print.append((attr_name.lower(), line))

        items_to_print.sort(key=lambda x: x[0])
        for _, line in items_to_print:
            print(line)

        print("}")

    print("@enduml")


generate_plantuml_simple('flattenCCMM/output/ccmm_merged.xsd')
